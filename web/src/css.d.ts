// Lets style={{ "--name": value }} pass the type checker
import "react";
declare module "react" {
  interface CSSProperties {
    [name: `--${string}`]: string | number | undefined;
  }
}
