"""
game.py - all the game rules live here.

Nothing in this file knows about HTML, CSS or the internet.
It only stores the game in a Python dictionary called `game`
and has functions that change it.

Most functions return TWO things: (ok, message)
  ok      -> True if it worked, False if the player did something not allowed
  message -> text we can show to the player
"""

MAX_TEAM_SIZE = 5        # Pokémon per team
NUMBER_OF_TEAMS = 3      # players
MAX_TEAM_NAME_LENGTH = 20
MIN_DAMAGE = 5           # an attack always does at least this much damage

# The whole game is stored here, in memory (no database).
# It is reset every time the server restarts.
game = {
    "teams": [],     # a list of 3 team dictionaries
    "battle": None,  # None until the battle starts
}


# ---------------------------------------------------------------
# Setup and small helpers
# ---------------------------------------------------------------

def reset_game():
    """Start over with 3 empty teams."""
    game["teams"] = []
    for number in range(1, NUMBER_OF_TEAMS + 1):
        game["teams"].append({
            "name": f"Team {number}",
            "pokemon": [],       # list of Pokémon dictionaries
            "active": 0,         # position of the Pokémon currently fighting
            "defending": False,  # True after the player chose "Defend"
        })
    game["battle"] = None


def battle_started():
    return game["battle"] is not None


def is_valid_index(value, limit):
    """True if value is a whole number from 0 up to (not including) limit."""
    return isinstance(value, int) and 0 <= value < limit


def count_alive(team):
    """How many Pokémon of this team still have HP left?"""
    alive = 0
    for pokemon in team["pokemon"]:
        if pokemon["current_hp"] > 0:
            alive += 1
    return alive


def team_power(team):
    """Team power = HP + Attack + Defense + Speed of every Pokémon, added up."""
    total = 0
    for pokemon in team["pokemon"]:
        total += pokemon["hp"] + pokemon["attack"] + pokemon["defense"] + pokemon["speed"]
    return total


def all_teams_ready():
    """True when every team has exactly 5 Pokémon."""
    for team in game["teams"]:
        if len(team["pokemon"]) != MAX_TEAM_SIZE:
            return False
    return True


def add_log(message):
    """Add one line to the battle log."""
    game["battle"]["log"].append(message)


# ---------------------------------------------------------------
# Team building
# ---------------------------------------------------------------

def set_team_name(team_index, new_name):
    if battle_started():
        return False, "The battle already started. Reset the game to change teams."
    if not is_valid_index(team_index, NUMBER_OF_TEAMS):
        return False, "That team does not exist."
    if not isinstance(new_name, str):
        return False, "Please type a team name."

    new_name = new_name.strip()
    if new_name == "":
        return False, "Please type a team name."
    if len(new_name) > MAX_TEAM_NAME_LENGTH:
        return False, f"Team names can have at most {MAX_TEAM_NAME_LENGTH} characters."

    # Two teams with the same name would confuse the battle log
    for index, team in enumerate(game["teams"]):
        if index != team_index and team["name"].lower() == new_name.lower():
            return False, "Another team already uses that name."

    game["teams"][team_index]["name"] = new_name
    return True, f"Team name saved: {new_name}"


def check_can_add_pokemon(team_index):
    """Returns an error message if we cannot add a Pokémon, otherwise None.
    We check this BEFORE asking the internet, to avoid a useless download.
    """
    if battle_started():
        return "The battle already started. Reset the game to change teams."
    if not is_valid_index(team_index, NUMBER_OF_TEAMS):
        return "That team does not exist."
    team = game["teams"][team_index]
    if len(team["pokemon"]) >= MAX_TEAM_SIZE:
        return f"{team['name']} is full ({MAX_TEAM_SIZE}/{MAX_TEAM_SIZE}). Remove a Pokémon first."
    return None


def add_pokemon(team_index, pokemon):
    """Add a Pokémon dictionary (from pokemon_api.py) to a team."""
    error = check_can_add_pokemon(team_index)
    if error:
        return False, error

    team = game["teams"][team_index]

    # No duplicates inside the same team
    for existing in team["pokemon"]:
        if existing["name"] == pokemon["name"]:
            return False, f"{pokemon['name']} is already in {team['name']}."

    # In battle, HP goes down. We keep the starting HP in max_hp.
    pokemon["max_hp"] = pokemon["hp"]
    pokemon["current_hp"] = pokemon["hp"]
    team["pokemon"].append(pokemon)
    return True, f"{pokemon['name']} joined {team['name']}!"


def remove_pokemon(team_index, pokemon_index):
    if battle_started():
        return False, "The battle already started. Reset the game to change teams."
    if not is_valid_index(team_index, NUMBER_OF_TEAMS):
        return False, "That team does not exist."
    team = game["teams"][team_index]
    if not is_valid_index(pokemon_index, len(team["pokemon"])):
        return False, "That Pokémon does not exist."

    removed = team["pokemon"].pop(pokemon_index)
    return True, f"{removed['name']} was removed from {team['name']}."


# ---------------------------------------------------------------
# Battle
# ---------------------------------------------------------------

def get_first_pokemon_speed(team_index):
    """Used to decide who plays first: speed of the team's first Pokémon."""
    return game["teams"][team_index]["pokemon"][0]["speed"]


def start_battle():
    if battle_started():
        return False, "The battle has already started."

    for team in game["teams"]:
        if len(team["pokemon"]) != MAX_TEAM_SIZE:
            return False, f"{team['name']} needs {MAX_TEAM_SIZE} Pokémon ({len(team['pokemon'])} so far)."

    # Every team starts with its first Pokémon in the arena
    for team in game["teams"]:
        team["active"] = 0
        team["defending"] = False

    # The team whose first Pokémon is fastest plays first.
    turn_order = sorted(range(NUMBER_OF_TEAMS), key=get_first_pokemon_speed, reverse=True)

    game["battle"] = {
        "turn_order": turn_order,         # e.g. [1, 2, 0] = team 2, then 3, then 1
        "current_team": turn_order[0],    # whose turn it is
        "turn": 1,
        "winner": None,                   # becomes a team number at the end
        "last_hit": None,                 # team that was just attacked (for the shake animation)
        "log": [],
    }
    first_team = game["teams"][turn_order[0]]
    add_log(f"The battle begins! {first_team['name']} goes first (its first Pokémon is the fastest).")
    return True, "The battle has started!"


def calculate_damage(attacker, defender):
    """Damage = attacker's Attack - half of the defender's Defense.
    Example: Attack 60 vs Defense 40  ->  60 - 20 = 40 damage.
    """
    damage = attacker["attack"] - defender["defense"] // 2
    return max(damage, MIN_DAMAGE)


def pick_next_pokemon(team):
    """After a Pokémon faints, send out the first Pokémon that can still fight."""
    for position, pokemon in enumerate(team["pokemon"]):
        if pokemon["current_hp"] > 0:
            team["active"] = position
            team["defending"] = False
            add_log(f"{team['name']} sends out {pokemon['name']}!")
            return
    add_log(f"{team['name']} has no Pokémon left and is out of the game!")


def do_attack(team_index, target_index):
    battle = game["battle"]

    if not is_valid_index(target_index, NUMBER_OF_TEAMS):
        return False, "Choose a team to attack."
    if target_index == team_index:
        return False, "You cannot attack your own team."

    my_team = game["teams"][team_index]
    target_team = game["teams"][target_index]
    if count_alive(target_team) == 0:
        return False, f"{target_team['name']} is already out of the game."

    attacker = my_team["pokemon"][my_team["active"]]
    defender = target_team["pokemon"][target_team["active"]]

    damage = calculate_damage(attacker, defender)

    # If the target chose "Defend", the damage is cut in half (once only).
    defense_note = ""
    if target_team["defending"]:
        damage = max(damage // 2, 1)
        target_team["defending"] = False
        defense_note = " (halved by Defend!)"

    defender["current_hp"] = max(defender["current_hp"] - damage, 0)
    battle["last_hit"] = target_index

    add_log(f"{my_team['name']}'s {attacker['name']} attacks {target_team['name']}'s "
            f"{defender['name']} for {damage} damage{defense_note}.")

    if defender["current_hp"] == 0:
        add_log(f"{defender['name']} fainted!")
        pick_next_pokemon(target_team)

    return True, "Attack done."


def do_defend(team_index):
    team = game["teams"][team_index]
    team["defending"] = True
    pokemon = team["pokemon"][team["active"]]
    add_log(f"{team['name']}'s {pokemon['name']} is defending. The next hit it takes will do half damage.")
    return True, "Defend activated."


def do_switch(team_index, pokemon_index):
    team = game["teams"][team_index]

    if not is_valid_index(pokemon_index, len(team["pokemon"])):
        return False, "Choose a Pokémon to switch to."
    if pokemon_index == team["active"]:
        return False, "That Pokémon is already fighting."

    new_pokemon = team["pokemon"][pokemon_index]
    if new_pokemon["current_hp"] <= 0:
        return False, "A defeated Pokémon cannot be selected."

    team["active"] = pokemon_index
    team["defending"] = False  # the new Pokémon is not defending
    add_log(f"{team['name']} switches to {new_pokemon['name']}.")
    return True, "Switch done."


def next_turn():
    """Give the turn to the next team that is still in the game."""
    battle = game["battle"]
    order = battle["turn_order"]
    position = order.index(battle["current_team"])

    for step in range(1, len(order) + 1):
        candidate = order[(position + step) % len(order)]
        if count_alive(game["teams"][candidate]) > 0:
            battle["current_team"] = candidate
            # A Defend only lasts until that team's next turn begins
            game["teams"][candidate]["defending"] = False
            break

    battle["turn"] += 1


def take_turn(action, target_team=None, pokemon_index=None):
    """The one function the website calls during a battle.
    action is "attack", "defend" or "switch".
    """
    battle = game["battle"]
    if battle is None:
        return False, "The battle has not started yet."
    if battle["winner"] is not None:
        return False, "The battle is over."

    team_index = battle["current_team"]
    battle["last_hit"] = None

    if action == "attack":
        ok, message = do_attack(team_index, target_team)
    elif action == "defend":
        ok, message = do_defend(team_index)
    elif action == "switch":
        ok, message = do_switch(team_index, pokemon_index)
    else:
        return False, "Unknown action."

    if not ok:
        return False, message  # not allowed -> it stays the same player's turn

    # Is only one team left? Then it wins!
    teams_left = []
    for index, team in enumerate(game["teams"]):
        if count_alive(team) > 0:
            teams_left.append(index)

    if len(teams_left) == 1:
        battle["winner"] = teams_left[0]
        add_log(f"{game['teams'][teams_left[0]]['name']} wins the battle!")
    else:
        next_turn()

    return True, message


# ---------------------------------------------------------------
# What we send to the web page
# ---------------------------------------------------------------

def get_state():
    """Everything the web page needs, in one dictionary (it becomes JSON)."""
    teams = []
    for team in game["teams"]:
        alive = count_alive(team)
        teams.append({
            "name": team["name"],
            "pokemon": team["pokemon"],
            "active": team["active"],
            "defending": team["defending"],
            "power": team_power(team),
            "alive_count": alive,
            "eliminated": battle_started() and alive == 0,
        })

    return {
        "max_team_size": MAX_TEAM_SIZE,
        "teams": teams,
        "all_ready": all_teams_ready(),
        "battle": game["battle"],
    }
