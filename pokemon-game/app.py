from flask import Flask, jsonify, redirect, render_template, request, url_for

import game
import pokemon_api

app = Flask(__name__)

# Create 3 empty teams when the server starts
game.reset_game()


def json_result(ok, message):
    """Send the answer back to the browser: did it work, a message, and the full game state."""
    answer = {"ok": ok, "message": message, "state": game.get_state()}
    status_code = 200 if ok else 400
    return jsonify(answer), status_code


def get_json_data():
    """Read the JSON sent by the browser. Always returns a dictionary."""
    data = request.get_json(silent=True)
    if isinstance(data, dict):
        return data
    return {}


#page html

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/teams")
def teams():
    return render_template("teams.html")


@app.route("/battle")
def battle():
    # No battle yet? Go back to team creation.
    if game.game["battle"] is None:
        return redirect(url_for("teams"))
    return render_template("battle.html")


#for game.js

@app.route("/api/state")
def api_state():
    return json_result(True, "")


@app.route("/api/team/<int:team_index>/name", methods=["POST"])
def api_set_team_name(team_index):
    data = get_json_data()
    ok, message = game.set_team_name(team_index, data.get("name"))
    return json_result(ok, message)


@app.route("/api/team/<int:team_index>/pokemon", methods=["POST"])
def api_add_pokemon(team_index):
    data = get_json_data()

    # 1) Can this team still get a Pokémon? (cheap check, no internet needed)
    error = game.check_can_add_pokemon(team_index)
    if error:
        return json_result(False, error)

    # 2) Ask PokéAPI for the Pokémon
    pokemon, error = pokemon_api.get_pokemon(data.get("name"))
    if error:
        return json_result(False, error)

    # 3) Put it in the team
    ok, message = game.add_pokemon(team_index, pokemon)
    return json_result(ok, message)


@app.route("/api/team/<int:team_index>/pokemon/<int:pokemon_index>", methods=["DELETE"])
def api_remove_pokemon(team_index, pokemon_index):
    ok, message = game.remove_pokemon(team_index, pokemon_index)
    return json_result(ok, message)


@app.route("/api/battle/start", methods=["POST"])
def api_start_battle():
    ok, message = game.start_battle()
    return json_result(ok, message)


@app.route("/api/battle/action", methods=["POST"])
def api_battle_action():
    data = get_json_data()
    ok, message = game.take_turn(data.get("action"), data.get("target"), data.get("pokemon_index"))
    return json_result(ok, message)


@app.route("/api/reset", methods=["POST"])
def api_reset():
    game.reset_game()
    return json_result(True, "New game ready. Create your teams!")


if __name__ == "__main__":
    # debug=True restarts the server when you edit a file.
    # Note: a restart also resets the game, because the game lives in memory.
    app.run(debug=True)
