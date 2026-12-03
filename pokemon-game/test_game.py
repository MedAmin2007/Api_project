"""
test_game.py - an optional script that checks the game works.

Run it with:   python test_game.py

It does NOT need the internet: the PokéAPI answers are replaced by
small fake answers (this is called "mocking"), so the tests always give
the same result. Each check prints OK or FAIL.
"""

from unittest.mock import patch

import requests

import game
import pokemon_api
from app import app

problems = 0


def check(description, condition):
    """Print OK or FAIL for one check."""
    global problems
    if condition:
        print("  OK    " + description)
    else:
        print("  FAIL  " + description)
        problems += 1


def make_pokemon(name, hp=100, attack=60, defense=40, speed=50):
    """A Pokémon dictionary shaped like the ones pokemon_api.py returns."""
    return {"name": name, "image": None, "types": ["normal"],
            "hp": hp, "attack": attack, "defense": defense, "speed": speed}


def fill_teams(speeds=(50, 90, 70)):
    """Reset the game and put 5 Pokémon in every team.
    speeds = speed of the FIRST Pokémon of team 1, 2 and 3.
    """
    game.reset_game()
    for team_index in range(3):
        for number in range(5):
            speed = speeds[team_index] if number == 0 else 10
            pokemon = make_pokemon(f"P{team_index}{number}", speed=speed)
            game.add_pokemon(team_index, pokemon)


# --- fake PokéAPI answers -------------------------------------------------

class FakeResponse:
    def __init__(self, status_code, data=None):
        self.status_code = status_code
        self.data = data

    def json(self):
        if self.data is None:
            raise ValueError("not json")
        return self.data


def fake_api_data(image=True, with_speed=True):
    stats = [
        {"base_stat": 35, "stat": {"name": "hp"}},
        {"base_stat": 55, "stat": {"name": "attack"}},
        {"base_stat": 40, "stat": {"name": "defense"}},
    ]
    if with_speed:
        stats.append({"base_stat": 90, "stat": {"name": "speed"}})
    sprites = {"front_default": None, "other": {"official-artwork": {"front_default": None}}}
    if image:
        sprites["other"]["official-artwork"]["front_default"] = "https://example.com/pikachu.png"
    return {"name": "pikachu", "stats": stats, "sprites": sprites,
            "types": [{"type": {"name": "electric"}}]}


# --- tests ----------------------------------------------------------------

def test_pokemon_api():
    print("\nPokéAPI helper")
    pokemon_api.cache.clear()

    with patch("pokemon_api.requests.get", return_value=FakeResponse(200, fake_api_data())):
        pokemon, error = pokemon_api.get_pokemon("  Pikachu ")
    check("valid name returns a Pokémon", pokemon is not None and error is None)
    check("stats are read correctly",
          pokemon["hp"] == 35 and pokemon["attack"] == 55 and pokemon["defense"] == 40 and pokemon["speed"] == 90)
    check("type and image are read", pokemon["types"] == ["electric"] and pokemon["image"].endswith("pikachu.png"))

    # The second call must come from the cache (no internet call)
    with patch("pokemon_api.requests.get", side_effect=AssertionError("should use cache")):
        again, error = pokemon_api.get_pokemon("pikachu")
    check("second call uses the cache", again is not None and error is None)

    pokemon_api.cache.clear()
    with patch("pokemon_api.requests.get", return_value=FakeResponse(404)):
        pokemon, error = pokemon_api.get_pokemon("notapokemon")
    check("unknown Pokémon gives a clear error", pokemon is None and "not a valid" in error)

    with patch("pokemon_api.requests.get", side_effect=requests.exceptions.Timeout()):
        pokemon, error = pokemon_api.get_pokemon("pikachu")
    check("timeout is handled", pokemon is None and "too long" in error)

    with patch("pokemon_api.requests.get", side_effect=requests.exceptions.ConnectionError()):
        pokemon, error = pokemon_api.get_pokemon("pikachu")
    check("no internet is handled", pokemon is None and "internet" in error)

    with patch("pokemon_api.requests.get", return_value=FakeResponse(500)):
        pokemon, error = pokemon_api.get_pokemon("pikachu")
    check("server error (500) is handled", pokemon is None and "500" in error)

    with patch("pokemon_api.requests.get", return_value=FakeResponse(200, None)):
        pokemon, error = pokemon_api.get_pokemon("pikachu")
    check("unreadable answer is handled", pokemon is None and error)

    with patch("pokemon_api.requests.get", return_value=FakeResponse(200, fake_api_data(with_speed=False))):
        pokemon, error = pokemon_api.get_pokemon("pikachu")
    check("missing stats are handled", pokemon is None and "stats" in error)

    with patch("pokemon_api.requests.get", return_value=FakeResponse(200, fake_api_data(image=False))):
        pokemon, error = pokemon_api.get_pokemon("pikachu")
    check("missing image gives image = None (the page shows a Poké Ball)",
          pokemon is not None and pokemon["image"] is None)

    pokemon, error = pokemon_api.get_pokemon("pika$chu")
    check("bad characters are rejected before any request", pokemon is None and error)
    pokemon, error = pokemon_api.get_pokemon("   ")
    check("empty name is rejected", pokemon is None and error)
    pokemon, error = pokemon_api.get_pokemon(None)
    check("non-text input is rejected", pokemon is None and error)
    check("'Mr. Mime' becomes 'mr-mime'", pokemon_api.clean_name("Mr. Mime") == "mr-mime")


def test_teams():
    print("\nTeam management")
    game.reset_game()

    ok, _ = game.set_team_name(0, "  Fire Squad ")
    check("team name is saved (and trimmed)", ok and game.game["teams"][0]["name"] == "Fire Squad")
    ok, _ = game.set_team_name(1, "fire squad")
    check("duplicate team name is rejected", not ok)
    ok, _ = game.set_team_name(1, "   ")
    check("empty team name is rejected", not ok)
    ok, _ = game.set_team_name(1, "x" * 50)
    check("too long team name is rejected", not ok)
    ok, _ = game.set_team_name(7, "Nope")
    check("unknown team number is rejected", not ok)

    for number in range(5):
        ok, _ = game.add_pokemon(0, make_pokemon(f"mon{number}"))
    check("5 Pokémon can be added", ok and len(game.game["teams"][0]["pokemon"]) == 5)
    ok, message = game.add_pokemon(0, make_pokemon("extra"))
    check("a 6th Pokémon is refused", not ok and len(game.game["teams"][0]["pokemon"]) == 5)

    ok, _ = game.remove_pokemon(0, 2)
    check("a Pokémon can be removed", ok and len(game.game["teams"][0]["pokemon"]) == 4)
    ok, _ = game.add_pokemon(0, make_pokemon("mon0"))
    check("the same Pokémon twice in a team is refused", not ok)
    ok, _ = game.add_pokemon(0, make_pokemon("replacement"))
    check("a replacement can be added after removing", ok)
    ok, _ = game.remove_pokemon(0, 99)
    check("removing a missing Pokémon is refused", not ok)

    # power = hp + attack + defense + speed = 100 + 60 + 40 + 50 = 250 per Pokémon
    game.reset_game()
    game.add_pokemon(0, make_pokemon("a"))
    game.add_pokemon(0, make_pokemon("b"))
    check("team power adds all stats (2 x 250 = 500)", game.team_power(game.game["teams"][0]) == 500)

    ok, _ = game.start_battle()
    check("battle cannot start with incomplete teams", not ok and not game.battle_started())


def test_battle():
    print("\nBattle rules")
    fill_teams(speeds=(50, 90, 70))
    ok, _ = game.start_battle()
    battle = game.game["battle"]
    check("battle starts when all teams have 5 Pokémon", ok)
    check("fastest first Pokémon plays first (order 2,3,1)", battle["turn_order"] == [1, 2, 0] and battle["current_team"] == 1)
    ok, _ = game.add_pokemon(0, make_pokemon("late"))
    check("teams cannot change during a battle", not ok)

    teams = game.game["teams"]

    # Team 2 attacks team 1: damage = 60 - 40 // 2 = 40
    ok, _ = game.take_turn("attack", 0)
    check("attack reduces HP by Attack - Defense/2 (100 -> 60)", ok and teams[0]["pokemon"][0]["current_hp"] == 60)
    check("turn passes to the next team", battle["current_team"] == 2)

    ok, _ = game.take_turn("attack", 2)
    check("you cannot attack your own team", not ok and battle["current_team"] == 2)
    ok, _ = game.take_turn("attack", None)
    check("attack without a target is refused", not ok)
    ok, _ = game.take_turn("dance")
    check("unknown action is refused", not ok)

    # Team 3 defends, then team 1 attacks it: 40 // 2 = 20 damage
    ok, _ = game.take_turn("defend")
    check("defend works", ok and teams[2]["defending"])
    ok, _ = game.take_turn("attack", 2)
    check("defend halves the damage (100 -> 80)", teams[2]["pokemon"][0]["current_hp"] == 80)
    check("defend ends after one hit", teams[2]["defending"] is False)

    # Now it is team 2's turn (index 1). Switch tests:
    check("it is team 2's turn again", battle["current_team"] == 1)
    ok, _ = game.take_turn("switch", pokemon_index=0)
    check("cannot switch to the Pokémon already fighting", not ok)
    teams[1]["pokemon"][2]["current_hp"] = 0  # pretend this one fainted
    ok, _ = game.take_turn("switch", pokemon_index=2)
    check("a defeated Pokémon cannot be selected", not ok)
    ok, _ = game.take_turn("switch", pokemon_index=3)
    check("switching to a healthy Pokémon works", ok and teams[1]["active"] == 3)

    # Defend is temporary: it also ends when the team's own turn comes back
    battle["current_team"] = 2
    game.take_turn("defend")           # team 3 defends, turn -> team 1
    game.take_turn("defend")           # team 1 defends, turn -> team 2
    game.take_turn("defend")           # team 2 defends, turn -> team 3 (defend of team 3 ends now)
    check("defend ends when that team's next turn starts", teams[2]["defending"] is False)

    # Fainting: the next Pokémon is sent out automatically
    fill_teams(speeds=(90, 50, 50))
    game.start_battle()
    teams = game.game["teams"]
    teams[1]["pokemon"][0]["current_hp"] = 10
    game.take_turn("attack", 1)
    check("a Pokémon at 0 HP is defeated", teams[1]["pokemon"][0]["current_hp"] == 0)
    check("the next healthy Pokémon is sent out", teams[1]["active"] == 1)
    check("HP never goes below 0", min(p["current_hp"] for p in teams[1]["pokemon"]) >= 0)


def test_victory():
    print("\nVictory")
    # Make every Pokémon super strong with low HP: every attack defeats one Pokémon
    game.reset_game()
    for team_index in range(3):
        for number in range(5):
            game.add_pokemon(team_index, make_pokemon(f"P{team_index}{number}", hp=10, attack=999))
    game.start_battle()
    battle = game.game["battle"]
    teams = game.game["teams"]

    safety = 0
    while battle["winner"] is None and safety < 100:
        me = battle["current_team"]
        target = None
        for index in range(3):
            if index != me and game.count_alive(teams[index]) > 0:
                target = index
                break
        game.take_turn("attack", target)
        safety += 1

    winner = battle["winner"]
    check("the battle ends with a winner", winner is not None)
    check("the winner still has Pokémon", game.count_alive(teams[winner]) > 0)
    others_out = all(game.count_alive(teams[i]) == 0 for i in range(3) if i != winner)
    check("the other teams have no Pokémon left", others_out)
    check("eliminated teams are marked in the state",
          all(game.get_state()["teams"][i]["eliminated"] for i in range(3) if i != winner))
    ok, _ = game.take_turn("attack", 0)
    check("no actions are allowed after the battle", not ok)


def test_web_routes():
    print("\nFlask routes (the web side)")
    client = app.test_client()
    game.reset_game()

    # Pretend PokéAPI works: every name gives a Pokémon with that name
    def fake_get_pokemon(name):
        return make_pokemon(name.strip().title(), speed=len(name)), None

    check("home page loads", client.get("/").status_code == 200)
    check("teams page loads", client.get("/teams").status_code == 200)
    check("battle page redirects before the battle starts", client.get("/battle").status_code == 302)

    answer = client.post("/api/team/0/name", json={"name": "Reds"})
    check("API: save team name", answer.status_code == 200 and answer.get_json()["state"]["teams"][0]["name"] == "Reds")
    answer = client.post("/api/team/0/name", json={})
    check("API: missing name gives an error, not a crash", answer.status_code == 400)
    answer = client.post("/api/team/0/name", data="not json", content_type="text/plain")
    check("API: invalid JSON gives an error, not a crash", answer.status_code == 400)

    with patch("pokemon_api.get_pokemon", side_effect=fake_get_pokemon):
        for team_index in range(3):
            for number in range(5):
                answer = client.post(f"/api/team/{team_index}/pokemon", json={"name": f"mon{team_index}{number}"})
        check("API: add 15 Pokémon", answer.status_code == 200 and answer.get_json()["state"]["all_ready"])
        answer = client.post("/api/team/0/pokemon", json={"name": "extra"})
        check("API: a 6th Pokémon is refused", answer.status_code == 400)

    with patch("pokemon_api.get_pokemon", return_value=(None, "'xyz' is not a valid Pokémon name.")):
        client.delete("/api/team/0/pokemon/0")
        answer = client.post("/api/team/0/pokemon", json={"name": "xyz"})
        check("API: invalid Pokémon name shows the error", answer.status_code == 400 and "not a valid" in answer.get_json()["message"])

    answer = client.delete("/api/team/0/pokemon/0")
    check("API: remove Pokémon", answer.status_code == 200)

    answer = client.post("/api/battle/start")
    check("API: battle cannot start with 4 Pokémon in a team", answer.status_code == 400)

    # Team 1 lost two Pokémon above, so add two new ones to fill it again
    with patch("pokemon_api.get_pokemon", side_effect=fake_get_pokemon):
        client.post("/api/team/0/pokemon", json={"name": "newmon1"})
        client.post("/api/team/0/pokemon", json={"name": "newmon2"})
    answer = client.post("/api/battle/start")
    check("API: battle starts", answer.status_code == 200 and answer.get_json()["state"]["battle"] is not None)
    check("battle page loads", client.get("/battle").status_code == 200)

    state = client.get("/api/state").get_json()["state"]
    me = state["battle"]["current_team"]
    target = (me + 1) % 3
    answer = client.post("/api/battle/action", json={"action": "attack", "target": target})
    check("API: attack works", answer.status_code == 200)
    answer = client.post("/api/battle/action", json={"action": "attack", "target": "abc"})
    check("API: attack with a bad target is refused", answer.status_code == 400)
    answer = client.post("/api/battle/action", json={"action": "switch", "pokemon_index": 99})
    check("API: switch with a bad number is refused", answer.status_code == 400)
    answer = client.post("/api/battle/action", json={"action": "defend"})
    check("API: defend works", answer.status_code == 200)

    answer = client.post("/api/reset")
    check("API: reset gives 3 empty teams", answer.status_code == 200 and answer.get_json()["state"]["battle"] is None
          and all(len(t["pokemon"]) == 0 for t in answer.get_json()["state"]["teams"]))


test_pokemon_api()
test_teams()
test_battle()
test_victory()
test_web_routes()

print()
if problems == 0:
    print("All checks passed!")
else:
    print(f"{problems} check(s) FAILED.")
    raise SystemExit(1)
