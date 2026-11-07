from flask import Flask, request, jsonify
import requests
import os
from dotenv import load_dotenv

app = Flask(__name__)

load_dotenv() # Reads .env file and loads its values

API_KEY = os.getenv("LASTFM_API_KEY")

if not API_KEY:
    raise RuntimeError("LASTFM_API_KEY is not defined. Add it to your .env file.")

URL = "http://ws.audioscrobbler.com/2.0/"

def clean_tracks(data):
    tracks = data["similartracks"]["track"]
    return [
        {
            "name": t["name"],
            "artist": t["artist"]["name"],
            "match": float(t["match"]),
            "playcount": int(t["playcount"]),
            "url": t["url"]
        }
        for t in tracks
    ]

def clean_artists(data):
    artists = data["similarartists"]["artist"]
    return [
        {
            "name": a["name"],
            "match": float(a["match"]),
            "url": a["url"]
        }
        for a in artists
    ]

def clean_tracks_genre(data):
    tracks = data["tracks"]["track"]
    return [
        {
            "name": t["name"],
            "artist": t["artist"]["name"],
            "rank": int(t["@attr"]["rank"]),
            "url": t["url"]
        }
        for t in tracks
    ]

track_cache = {}

def get_track_playcount(artist_name, track_name):

    # Avoid large number of API calls
    key = (artist_name, track_name)
    if key in track_cache:
        return track_cache[key]

    params = {
        "method": "track.getinfo",
        "artist": artist_name,
        "track": track_name,
        "api_key": API_KEY,
        "format": "json"
    }

    try:
        response = requests.get(URL, params=params)
        data = response.json() # Parses JSON-formatted response into a Python dictionary or list
        playcount = int(data["track"]["playcount"])
    except (requests.exceptions.RequestException, KeyError, ValueError):
        return 0

    track_cache[key] = playcount
    return playcount

artist_cache = {}

def get_artist_listeners(artist_name):

    # Avoid large number of API calls
    if artist_name in artist_cache:
        return artist_cache[artist_name]

    params = {
        "method": "artist.getinfo",
        "artist": artist_name,
        "api_key": API_KEY,
        "format": "json"
    }

    try:
        response = requests.get(URL, params=params)
        data = response.json() # Parses JSON-formatted response into a Python dictionary or list
        listeners = int(data["artist"]["stats"]["listeners"])
    except (requests.exceptions.RequestException, KeyError, ValueError):
        return 0

    artist_cache[artist_name] = listeners
    return listeners

def add_track_playcount(tracks):
    keys = list({(t["artist"], t["name"]) for t in tracks}) # Use set to eliminate duplicates
    playcounts = {(artist_name, track_name): get_track_playcount(artist_name, track_name) for artist_name, track_name in keys}

    for t in tracks:
        t["playcount"] = playcounts[(t["artist"], t["name"])]

def add_track_artist_popularity(tracks):
    artists = list({t["artist"] for t in tracks}) # Use set to eliminate duplicates
    listeners = {name: get_artist_listeners(name) for name in artists}

    for t in tracks:
        t["artist_listeners"] = listeners[t["artist"]]

def add_artist_popularity(artists):
    names = list({a["name"] for a in artists}) # Use set to eliminate duplicates
    listeners = {name: get_artist_listeners(name) for name in names}

    for a in artists:
        a["artist_listeners"] = listeners[a["name"]]

@app.route('/')
def home():
    return "Hello World"

@app.route('/similar-songs')
def get_similar_songs():
    artist = request.args.get('artist')
    track = request.args.get('track')

    if not artist or not track:
        return jsonify({"error": "Please provide both an artist and a track name."}), 400

    params = {
        "method": "track.getsimilar",
        "artist": artist,
        "track": track,
        "api_key": API_KEY,
        "format": "json"
    }

    response = requests.get(URL, params=params)
    data = response.json() # Parses JSON-formatted response into a Python dictionary or list

    if "error" in data:
        return jsonify({"error": f"{data.get("message")}"}), 404

    tracks = clean_tracks(data)

    # SORTING - MOVE LATER PROBABLY - ADD OTHER SORT METHODS

    sort = request.args.get('sort', 'match') # Defaults to 'match' if not specified
    order = request.args.get('order', 'desc') # Defaults to 'desc' if not specified

    # (arg, var) pairs
    sort_fields = {
        "match": "match",
        "popularity": "playcount",
        "artist_popularity": "artist_listeners"
    }

    if sort not in sort_fields:
        return jsonify({"error": f"Invalid sort option: {sort}"}), 400

    if order not in ("desc", "asc"):
        return jsonify({"error": f"Invalid order: {order}. Use 'asc' or 'desc'."}), 400

    if sort == "artist_popularity":
        add_track_artist_popularity(tracks)

    tracks.sort(key=lambda t: t[sort_fields[sort]], reverse=(order == "desc"))

    # END OF SORTING
    
    return jsonify(tracks)

@app.route('/similar-artists')
def get_similar_artists():
    artist = request.args.get('artist')

    if not artist:
        return jsonify({"error": "Please provide an artist name."}), 400

    params = {
        "method": "artist.getsimilar",
        "artist": artist,
        "api_key": API_KEY,
        "format": "json"
    }

    response = requests.get(URL, params=params)
    data = response.json() # Parses JSON-formatted response into a Python dictionary or list

    if "error" in data:
        return jsonify({"error": f"{data.get("message")}"}), 404

    artists = clean_artists(data)

    # SORTING - MOVE LATER PROBABLY - ADD OTHER SORT METHODS

    sort = request.args.get('sort', 'match') # Defaults to 'match' if not specified
    order = request.args.get('order', 'desc') # Defaults to 'desc' if not specified

    # (arg, var) pairs
    sort_fields = {
        "match": "match",
        "artist_popularity": "artist_listeners"
    }

    if sort not in sort_fields:
        return jsonify({"error": f"Invalid sort option: {sort}"}), 400

    if order not in ("desc", "asc"):
        return jsonify({"error": f"Invalid order: {order}. Use 'asc' or 'desc'."}), 400

    if sort == "artist_popularity":
        add_artist_popularity(artists)

    artists.sort(key=lambda t: t[sort_fields[sort]], reverse=(order == "desc"))

    # END OF SORTING
    
    return jsonify(artists)

@app.route('/genre-songs')
def get_genre_songs():
    tag = request.args.get('tag')

    if not tag:
        return jsonify({"error": "Please provide a tag."}), 400

    page = request.args.get('page', '1') # Defaults to '1' if not specified

    if not page.isdigit() or int(page) < 1:
        return jsonify({"error": "Page number must be a positive integer."}), 400

    page = int(page)

    params = {
        "method": "tag.gettoptracks",
        "tag": tag,
        "limit": 50,
        "page": page,
        "api_key": API_KEY,
        "format": "json"
    }

    response = requests.get(URL, params=params)
    data = response.json() # Parses JSON-formatted response into a Python dictionary or list

    if "error" in data:
        return jsonify({"error": f"{data.get("message")}"}), 404

    total_pages = int(data["tracks"]["@attr"]["totalPages"]) # Might be total instead of totalPages
    if page > total_pages:
        return jsonify({"error": f"Page {page} is past the last page ({total_pages})."}), 404

    tracks = clean_tracks_genre(data)

    # SORTING - MOVE LATER PROBABLY - ADD OTHER SORT METHODS

    sort = request.args.get('sort', 'rank') # Defaults to 'match' if not specified
    order = request.args.get('order', 'asc') # Defaults to 'asc' if not specified

    # (arg, var) pairs
    sort_fields = {
        "rank": "rank",
        "popularity": "playcount",
        "artist_popularity": "artist_listeners"
    }

    if sort not in sort_fields:
        return jsonify({"error": f"Invalid sort option: {sort}"}), 400

    if order not in ("desc", "asc"):
        return jsonify({"error": f"Invalid order: {order}. Use 'asc' or 'desc'."}), 400

    if sort == "popularity":
        add_track_playcount(tracks)

    if sort == "artist_popularity":
        add_track_artist_popularity(tracks)

    tracks.sort(key=lambda t: t[sort_fields[sort]], reverse=(order == "desc"))

    # END OF SORTING
    
    return jsonify(tracks)

if __name__ == '__main__':
    app.run(debug=True)