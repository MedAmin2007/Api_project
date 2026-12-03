"""
pokemon_api.py - gets Pokémon information from PokéAPI (https://pokeapi.co).

This file only does ONE job: given a name, return a small, clean dictionary
with the data our game needs (name, image, types, hp, attack, defense, speed).
"""

import copy
import requests

POKEAPI_URL = "https://pokeapi.co/api/v2/pokemon/"
REQUEST_TIMEOUT = 10  # seconds to wait before giving up

# A "cache" remembers Pokémon we already downloaded,
# so we don't ask the internet twice for the same Pokémon.
cache = {}


def clean_name(raw_name):
    """Turn what the player typed into the format PokéAPI expects.
    Example: '  Mr. Mime ' -> 'mr-mime'
    """
    if not isinstance(raw_name, str):
        return ""
    name = raw_name.strip().lower()
    name = name.replace(".", "").replace("'", "")  # "farfetch'd" -> "farfetchd"
    name = name.replace(" ", "-")                  # spaces become hyphens
    return name


def is_valid_name(name):
    """Allow only letters, numbers and hyphens (and a sensible length)."""
    if name == "" or len(name) > 30:
        return False
    for letter in name:
        if not (letter.isalnum() or letter == "-"):
            return False
    return True


def get_image_url(data):
    """Find the best picture. Returns None if the API has no picture."""
    sprites = data.get("sprites") or {}
    other = sprites.get("other") or {}
    artwork = other.get("official-artwork") or {}
    # Try the official artwork first, then the small sprite.
    return artwork.get("front_default") or sprites.get("front_default")


def extract_pokemon_data(data):
    """Pick only the fields we need from PokéAPI's big answer.
    Returns a dictionary, or None if something important is missing.
    """
    try:
        # Stats come as a list: [{"base_stat": 35, "stat": {"name": "hp"}}, ...]
        # We turn it into a simple dictionary: {"hp": 35, ...}
        stats = {}
        for item in data["stats"]:
            stats[item["stat"]["name"]] = item["base_stat"]

        for needed in ("hp", "attack", "defense", "speed"):
            if not isinstance(stats.get(needed), int):
                return None

        # Types also come as a list, e.g. ["electric"]
        types = []
        for item in data["types"]:
            types.append(item["type"]["name"])
        if not types:
            types = ["unknown"]

        return {
            "name": data["name"].replace("-", " ").title(),  # "mr-mime" -> "Mr Mime"
            "image": get_image_url(data),                    # can be None
            "types": types,
            "hp": stats["hp"],
            "attack": stats["attack"],
            "defense": stats["defense"],
            "speed": stats["speed"],
        }
    except (KeyError, TypeError, AttributeError):
        # The data did not look like we expected
        return None


def get_pokemon(raw_name):
    """Download one Pokémon.

    Returns TWO things: (pokemon, error_message)
      - success: (dictionary, None)
      - failure: (None, "text explaining what went wrong")
    """
    name = clean_name(raw_name)

    if name == "":
        return None, "Please type a Pokémon name."
    if not is_valid_name(name):
        return None, "Pokémon names can only contain letters, numbers and hyphens."

    # Already downloaded before? Use the saved copy.
    if name in cache:
        return copy.deepcopy(cache[name]), None

    # Ask PokéAPI. Many things can go wrong, so we use try/except.
    try:
        response = requests.get(POKEAPI_URL + name, timeout=REQUEST_TIMEOUT)
    except requests.exceptions.Timeout:
        return None, "PokéAPI took too long to answer. Please try again."
    except requests.exceptions.ConnectionError:
        return None, "Cannot reach PokéAPI. Check your internet connection."
    except requests.exceptions.RequestException:
        return None, "Something went wrong while contacting PokéAPI."

    if response.status_code == 404:
        return None, f"'{raw_name.strip()}' is not a valid Pokémon name."
    if response.status_code != 200:
        return None, f"PokéAPI returned an error (status {response.status_code}). Try again later."

    try:
        data = response.json()
    except ValueError:
        return None, "PokéAPI sent an answer we could not read."

    pokemon = extract_pokemon_data(data)
    if pokemon is None:
        return None, "PokéAPI did not return all the stats for this Pokémon."

    cache[name] = pokemon
    return copy.deepcopy(pokemon), None
