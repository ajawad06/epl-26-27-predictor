// The Premier League trophy in a photo studio, drawn with three.js.
// The model is made in Blender by blender/trophy.py. Here we add the names
// on the base and the ribbons in the colour of the chosen club.
// It turns slowly by itself and can be dragged to spin it.
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { CLUB_COLOUR, clubName } from "../data";
import { trophyModel } from "../trophyModel";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";

export interface Champion {
  season: string;
  team: string;
}

const GROUND = -2.6;
const IDLE_SPEED = 0.3; // radians per second
const REFLECTED = 1; // layer for things the silver should reflect

function canvasTexture(w: number, h: number, paint: (c: CanvasRenderingContext2D) => void) {
  const el = document.createElement("canvas");
  el.width = w;
  el.height = h;
  paint(el.getContext("2d")!);
  const t = new THREE.CanvasTexture(el);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

/** Textures drawn here have to follow the direction Blender's model uses. */
function wrapAround(t: THREE.Texture) {
  t.flipY = false;
  t.wrapS = THREE.RepeatWrapping;
  return t;
}

/** Champions in rows around the base, as on the real trophy. The last line waits for this season. */
function engraving(champions: Champion[], season: string) {
  const ROWS = 5, W = 4096, H = 400;
  const lines = [...champions, { season, team: "" }];
  const columns = Math.ceil(lines.length / ROWS);
  const t = canvasTexture(W, H, (c) => {
    c.fillStyle = "#f2f4f5";
    c.fillRect(0, 0, W, H);
    c.fillStyle = "#26332d";
    c.font = '600 60px "Archivo Variable"';
    c.textBaseline = "middle";
    lines.forEach((l, i) => {
      const x = Math.floor(i / ROWS) * (W / columns) + 130;
      const y = 48 + (i % ROWS) * 76;
      c.fillText(clubName(l.team).toUpperCase(), x, y, 760);
      c.fillText(l.season.replace("/", "-"), x + 800, y);
    });
  });
  t.offset.x = 0.5 / columns; // one full column faces forward
  return wrapAround(t);
}

/** Ribbon cloth with the league's name along it. */
function ribbonCloth(colour: string) {
  const t = canvasTexture(1536, 256, (c) => {
    c.fillStyle = colour;
    c.fillRect(0, 0, 1536, 256);
    c.fillStyle = "#f3efec";
    c.font = '600 132px "Archivo Variable"';
    c.textAlign = "center";
    c.textBaseline = "middle";
    c.fillText("Premier League", 768, 134, 1200);
  });
  t.repeat.x = 1 / 6;
  return wrapAround(t);
}

/** The soft dark patch where the base meets the floor. */
function contactShadow() {
  return canvasTexture(512, 512, (c) => {
    const g = c.createRadialGradient(256, 256, 120, 256, 256, 256);
    g.addColorStop(0, "rgba(18,20,22,0.6)");
    g.addColorStop(0.3, "rgba(18,20,22,0.16)");
    g.addColorStop(1, "rgba(18,20,22,0)");
    c.fillStyle = g;
    c.fillRect(0, 0, 512, 512);
  });
}

/** A softbox: brightest in the middle and fading at the edges, like a real studio light. */
function softbox(x: number, y: number, z: number, w: number, h: number, power: number) {
  const glow = canvasTexture(64, 64, (c) => {
    c.fillStyle = "#000";
    c.fillRect(0, 0, 64, 64);
    c.filter = "blur(5px)";
    c.fillStyle = "#fff";
    c.fillRect(9, 9, 46, 46);
  });
  const m = new THREE.Mesh(
    new THREE.PlaneGeometry(w, h),
    new THREE.MeshBasicMaterial({
      color: new THREE.Color(power, power, power), map: glow, side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending, depthWrite: false, transparent: true,
    }),
  );
  m.position.set(x, y, z);
  m.lookAt(0, 0, 0);
  return m;
}

/** The studio the metal reflects: a pale backdrop and floor, a dark room behind the camera, and lights. */
function studio() {
  const room = new THREE.Group();
  const walls = new THREE.SphereGeometry(30, 48, 32);
  const p = walls.attributes.position;
  const shade = new Float32Array(p.count * 3);
  for (let i = 0; i < p.count; i++) {
    const back = THREE.MathUtils.smoothstep(-p.getZ(i) / 30, -0.55, 0.5);
    const floor = THREE.MathUtils.smoothstep(-p.getY(i) / 30, 0.1, 0.6);
    const v = Math.max(0.035 + 0.6 * back, 0.42 * floor);
    shade.set([v, v * 1.01, v * 1.03], i * 3);
  }
  walls.setAttribute("color", new THREE.BufferAttribute(shade, 3));
  room.add(new THREE.Mesh(walls, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide })));
  room.add(softbox(-9, 3, 7, 6, 15, 5));     // main light, left
  room.add(softbox(10, 2, 4, 2.6, 15, 4));   // thin light, right
  room.add(softbox(2.6, 4, 13, 1.1, 9, 1.6)); // small one near the camera
  room.add(softbox(0, 13, 1, 11, 8, 2.6));   // overhead
  room.add(softbox(-1, 11, 10, 15, 6, 1.5)); // high and in front, for the engraved band
  return room;
}

/** Make a metal also reflect a second picture that turns with the trophy. */
function reflectNearby(metal: THREE.MeshStandardMaterial, picture: THREE.CubeTexture, turn: { value: THREE.Matrix3 }) {
  const m = metal.clone();
  m.onBeforeCompile = (shader) => {
    shader.uniforms.nearby = { value: picture };
    shader.uniforms.turn = turn;
    const plain = "return envMapColor.rgb * envMapIntensity;";
    const mixed = `vec4 close = textureLod(nearby, turn * reflectVec, 1.2 + roughness * 7.0);
      return mix(envMapColor.rgb * envMapIntensity, close.rgb, close.a);`;
    const chunk = THREE.ShaderChunk.envmap_physical_pars_fragment;
    const at = chunk.indexOf(plain, chunk.indexOf("vec3 getIBLRadiance"));
    shader.fragmentShader = shader.fragmentShader.replace(
      "#include <envmap_physical_pars_fragment>",
      "uniform samplerCube nearby;\nuniform mat3 turn;\n" + chunk.slice(0, at) + mixed + chunk.slice(at + plain.length),
    );
  };
  return m;
}

/** Load the Blender model and add the parts that depend on our data. */
async function loadTrophy(champions: Champion[], season: string) {
  // The file is compressed so it downloads faster. The decoder unpacks it
  const { scene } = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).parseAsync(await trophyModel(), "");
  const names = engraving(champions, season);
  scene.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    o.castShadow = true;
    o.layers.enable(REFLECTED);
    if (o.material.name === "engraved") Object.assign(o.material, { map: names, color: new THREE.Color("#ffffff") });
    if (/handle|shelf/.test(o.name)) {
      // Flat bars act like mirrors, so soften them or they turn black
      o.material = o.material.clone();
      Object.assign(o.material, { roughness: 0.42, envMapIntensity: 1.5 });
    }
    if (o.material.name === "ribbon") {
      // Printed outside, plain inside
      o.material.side = THREE.FrontSide;
      o.receiveShadow = true;
      const plain = new THREE.MeshStandardMaterial({
        name: "lining", roughness: 0.6, side: THREE.BackSide, vertexColors: o.material.vertexColors,
      });
      const lining = new THREE.Mesh(o.geometry, plain);
      lining.layers.enable(REFLECTED);
      o.parent!.add(lining);
      lining.position.copy(o.position);
      lining.quaternion.copy(o.quaternion);
      lining.scale.copy(o.scale);
    }
  });
  return scene;
}

/** Tie ribbons in a club's colour. */
function setRibbons(trophy: THREE.Object3D, team: string) {
  const colour = CLUB_COLOUR[team] ?? "#d4051c";
  const cloth = ribbonCloth(colour);
  trophy.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    if (o.material.name === "lining") o.material.color.set(colour);
    if (o.material.name === "ribbon") {
      if (o.material.map !== cloth) o.material.map?.dispose();
      Object.assign(o.material, { map: cloth, color: new THREE.Color("#ffffff"), needsUpdate: true });
    }
  });
}

export default function Trophy({ champions, season, winner }: { champions: Champion[]; season: string; winner: string }) {
  const host = useRef<HTMLDivElement>(null);
  const team = useRef(winner);
  const dress = useRef<((team: string) => void) | null>(null); // ready once the model has loaded

  useEffect(() => {
    const el = host.current!;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
    } catch {
      return; // no WebGL: the picture of the trophy stays
    }
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
    renderer.toneMapping = THREE.NeutralToneMapping;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.autoUpdate = false;
    el.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const room = studio();
    room.traverse((o) => o.layers.set(REFLECTED)); // seen in reflections, not on the page
    scene.add(room);
    const camera = new THREE.PerspectiveCamera(24, 1, 0.1, 100);
    const sun = new THREE.DirectionalLight("#ffffff", 1.1);
    sun.position.set(-4, 10, 4);
    sun.castShadow = true;
    sun.layers.enable(REFLECTED);
    sun.shadow.mapSize.set(512, 512);
    sun.shadow.radius = 5;
    sun.shadow.normalBias = 0.02;
    Object.assign(sun.shadow.camera, { left: -4, right: 4, top: 4, bottom: -4 });
    scene.add(sun);

    // What the metal reflects: a picture of the studio, taken from the middle
    const probe = new THREE.WebGLCubeRenderTarget(256, { type: THREE.HalfFloatType });
    const eye = new THREE.CubeCamera(0.05, 60, probe);
    eye.layers.set(REFLECTED);
    scene.add(eye);
    const blur = new THREE.PMREMGenerator(renderer);
    eye.update(renderer, scene);
    const empty = blur.fromCubemap(probe.texture);
    scene.environment = empty.texture;
    room.visible = false;

    const floor = new THREE.Mesh(new THREE.PlaneGeometry(9, 5), new THREE.ShadowMaterial({ opacity: 0.1 }));
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = GROUND;
    floor.receiveShadow = true;
    const contact = new THREE.Mesh(
      new THREE.PlaneGeometry(3, 3),
      new THREE.MeshBasicMaterial({ map: contactShadow(), transparent: true, depthWrite: false, toneMapped: false }),
    );
    contact.rotation.x = -Math.PI / 2;
    contact.position.y = GROUND + 0.002;
    scene.add(floor, contact);

    let trophy: THREE.Object3D | null = null;
    let frame = 0, last = 0, visible = true, dead = false;
    let speed = 0; // starts still, like the picture, then turns slowly
    let dragX: number | null = null;
    let turning = false; // waits until the picture is gone

    // The ribbons and handles also show in the cup. They turn with it, so one
    // picture of them is enough: we only rotate it to match the trophy.
    const near = new THREE.WebGLCubeRenderTarget(512, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
    const turn = { value: new THREE.Matrix3() };
    const draw = () => {
      if (trophy) turn.value.setFromMatrix4(new THREE.Matrix4().makeRotationY(-trophy.rotation.y));
      renderer.shadowMap.needsUpdate = true;
      renderer.render(scene, camera);
    };
    const loop = (t: number) => {
      const dt = Math.min((t - last) / 1000, 0.05);
      last = t;
      if (trophy && turning && dragX === null) {
        speed += ((still ? 0 : IDLE_SPEED) - speed) * (1 - Math.exp(-dt * 1.6));
        trophy.rotation.y += speed * dt;
      }
      draw();
      frame = visible ? requestAnimationFrame(loop) : 0;
    };

    // Fill the height, or step back when the space is narrow
    const resize = () => {
      const w = el.clientWidth, h = el.clientHeight;
      if (!w || !h) return;
      renderer.setSize(w, h);
      camera.aspect = w / h;
      camera.position.set(0, 0.9, 14.6 * Math.max(1, (0.62 * h) / w));
      camera.lookAt(0, -0.1, 0);
      camera.updateProjectionMatrix();
      draw();
    };

    const down = (e: PointerEvent) => { dragX = e.clientX; renderer.domElement.setPointerCapture(e.pointerId); };
    const move = (e: PointerEvent) => {
      if (dragX === null || !trophy) return;
      const d = (e.clientX - dragX) * 0.01;
      trophy.rotation.y += d;
      speed = Math.max(-9, Math.min(9, d * 60));
      dragX = e.clientX;
    };
    const up = () => { dragX = null; };
    renderer.domElement.addEventListener("pointerdown", down);
    renderer.domElement.addEventListener("pointermove", move);
    renderer.domElement.addEventListener("pointerup", up);
    renderer.domElement.addEventListener("pointercancel", up);

    const sizer = new ResizeObserver(resize);
    sizer.observe(el);
    // Stop drawing when the trophy is scrolled out of view
    const watcher = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      if (visible && !frame) { last = performance.now(); frame = requestAnimationFrame(loop); }
    });
    watcher.observe(el);

    // The names need the font to be ready before they are drawn. Asking for
    // one plain letter stops the browser downloading fonts for other alphabets too
    document.fonts.load('600 60px "Archivo Variable"', "P")
      .then(() => loadTrophy(champions, season))
      .then((model) => {
        if (dead) return;
        trophy = model;
        trophy.position.y = GROUND;
        const silver: THREE.Mesh[] = [];
        trophy.traverse((o) => {
          if (o instanceof THREE.Mesh && ["silver", "engraved", "lettering"].includes(o.material.name) && !/handle|shelf/.test(o.name)) silver.push(o);
        });
        silver.forEach((m) => { m.material = reflectNearby(m.material as THREE.MeshStandardMaterial, near.texture, turn); });
        scene.add(trophy);
        const lens = new THREE.CubeCamera(0.05, 60, near);
        lens.layers.set(REFLECTED);
        dress.current = (name) => {
          setRibbons(model, name);
          // Take the picture of the ribbons again, so the silver reflects the new colour
          const angle = model.rotation.y;
          model.rotation.y = 0;
          silver.forEach((m) => { m.visible = false; });
          lens.update(renderer, scene);
          silver.forEach((m) => { m.visible = true; });
          model.rotation.y = angle;
        };
        dress.current(team.current);
        trophy.rotation.y = 0; // facing the front, like the picture
        draw();
        el.dataset.ready = "";
        setTimeout(() => { turning = true; }, 350);
      })
      .catch((e) => console.error("Could not load the trophy", e)); // the picture stays

    return () => {
      dead = true;
      dress.current = null;
      cancelAnimationFrame(frame);
      visible = false;
      sizer.disconnect();
      watcher.disconnect();
      scene.traverse((o) => {
        if (!(o instanceof THREE.Mesh)) return;
        o.geometry.dispose();
        o.material.map?.dispose();
        o.material.dispose();
      });
      empty.dispose();
      near.dispose();
      probe.dispose();
      blur.dispose();
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, [champions, season]);

  useEffect(() => {
    team.current = winner;
    dress.current?.(winner);
  }, [winner]);

  return (
    <div ref={host} className="trophy-3d" role="img"
      aria-label={`The Premier League trophy, turning slowly, with ribbons in ${winner} colours.`} />
  );
}
