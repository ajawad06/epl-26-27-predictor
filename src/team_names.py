"""Give every club one name across all data sources.

The sources spell clubs differently, for example "Man United",
"Manchester United" and "Man Utd". We map all of them to one name.
An unknown spelling raises an error so it can be added here.
"""

# Our name for each club, followed by the other spellings used by the sources
TEAM_ALIASES = {
    "Arsenal": ["Arsenal FC"],
    "Aston Villa": [],
    "Birmingham": ["Birmingham City"],
    "Blackburn": ["Blackburn Rovers"],
    "Blackpool": ["Blackpool FC"],
    "Bolton": ["Bolton Wanderers"],
    "Bournemouth": ["AFC Bournemouth"],
    "Brentford": ["Brentford FC"],
    "Brighton": ["Brighton & Hove Albion", "Brighton and Hove Albion"],
    "Burnley": ["Burnley FC"],
    "Cardiff": ["Cardiff City"],
    "Charlton": ["Charlton Athletic"],
    "Chelsea": ["Chelsea FC"],
    "Coventry": ["Coventry City"],
    "Crystal Palace": [],
    "Derby": ["Derby County"],
    "Everton": ["Everton FC"],
    "Fulham": ["Fulham FC"],
    "Huddersfield": ["Huddersfield Town"],
    "Hull": ["Hull City"],
    "Ipswich": ["Ipswich Town"],
    "Leeds": ["Leeds United"],
    "Leicester": ["Leicester City"],
    "Liverpool": ["Liverpool FC"],
    "Luton": ["Luton Town"],
    "Man City": ["Manchester City"],
    "Man United": ["Manchester United", "Man Utd"],
    "Middlesbrough": ["Middlesbrough FC"],
    "Newcastle": ["Newcastle United"],
    "Norwich": ["Norwich City"],
    "Nott'm Forest": ["Nottingham Forest"],
    "Portsmouth": ["Portsmouth FC"],
    "QPR": ["Queens Park Rangers"],
    "Reading": ["Reading FC"],
    "Sheffield United": ["Sheffield Utd"],
    "Southampton": ["Southampton FC"],
    "Stoke": ["Stoke City"],
    "Sunderland": ["Sunderland AFC"],
    "Swansea": ["Swansea City"],
    "Tottenham": ["Tottenham Hotspur", "Spurs"],
    "Watford": ["Watford FC"],
    "West Brom": ["West Bromwich Albion"],
    "West Ham": ["West Ham United"],
    "Wigan": ["Wigan Athletic"],
    "Wolves": ["Wolverhampton Wanderers"],
}

# Lookup table from any spelling to our name
_LOOKUP = {}
for canonical, aliases in TEAM_ALIASES.items():
    for name in [canonical, *aliases]:
        _LOOKUP[name.strip().lower()] = canonical


def harmonize(name: str) -> str:
    """Return our name for a club, or raise an error if the spelling is unknown."""
    key = str(name).strip().lower()
    if key not in _LOOKUP:
        raise KeyError(f"Unknown team name {name!r}: add it to TEAM_ALIASES")
    return _LOOKUP[key]


def transfermarkt_names() -> dict:
    """Map each Transfermarkt spelling to our name."""
    out = {}
    for canonical, aliases in TEAM_ALIASES.items():
        for name in [canonical, *aliases]:
            out[name] = canonical
    return out
