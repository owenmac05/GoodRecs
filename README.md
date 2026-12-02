# GoodRecs

A Flask REST API for music discovery, built on the [Last.fm API](https://www.last.fm/api). It finds similar tracks, similar artists, and top tracks by genre, and can re-sort the results by similarity, track popularity, or artist popularity.

**Status: ON HOLD - This project was built on the Last.fm API because it was free and accessible to everyone. As of December 1st 2026, creating/maintaining an active API key requires a Last.fm Pro subscription.**

The backend API works. There is no frontend yet.

## Endpoints

| Endpoint | Required parameters | Description |
|----------|--------------------|-------------|
| `GET /similar-songs` | `artist`, `track` | Tracks similar to the given track |
| `GET /similar-artists` | `artist` | Artists similar to the given artist |
| `GET /genre-songs` | `tag` | Top tracks for a genre or tag, 50 per page |

Optional parameters:

| Parameter | Applies to | Values | Default |
|-----------|-----------|--------|---------|
| `sort` | all three | see below | `match` (`rank` for `/genre-songs`) |
| `order` | all three | `asc`, `desc` | `desc` (`asc` for `/genre-songs`) |
| `page` | `/genre-songs` | positive integer | `1` (top 50 songs) |

Sort options:

| Endpoint | sort values |
|----------|---------------|
| `/similar-songs` | `match`, `popularity`, `artist_popularity` |
| `/similar-artists` | `match`, `artist_popularity` |
| `/genre-songs` | `rank`, `popularity`, `artist_popularity` |

`popularity` sorts by a track's play count, and `artist_popularity` sorts by the artist's listener count. Both are fetched from Last.fm on demand.

### Format examples

```bash
curl "http://127.0.0.1:5000/similar-songs?artist=<artist>&track=<track>&sort=popularity&order=desc"
curl "http://127.0.0.1:5000/similar-artists?artist=<artist>&sort=artist_popularity"
curl "http://127.0.0.1:5000/genre-songs?tag=<genre>&page=2"
```

Example response shape for `/similar-songs`:

```json
[
  {
    "name": "<track name>",
    "artist": "<artist name>",
    "match": 0.0,
    "playcount": 0,
    "url": "<Last.fm URL>"
  }
]
```

Errors come back as JSON with an HTTP status code, for example a `400` for a missing parameter or invalid sort and order values, and a `404` when Last.fm returns an error or the page is past the last one.

## Tech stack

Python, Flask, requests, python-dotenv, Last.fm API

## Setup

Requires Python 3.12 or later and a free [Last.fm API key](https://www.last.fm/api/account/create).

```bash
git clone https://github.com/owenmac05/GoodRecs
cd goodrecs
pip install flask requests python-dotenv
cp .env.example .env     # then add your key: LASTFM_API_KEY=your_key_here
python app.py
```

The server runs at `http://127.0.0.1:5000`.

## How it works

- Each endpoint calls the matching Last.fm method (`track.getsimilar`, `artist.getsimilar`, or `tag.gettoptracks`) and returns a cleaned-up JSON list.
- Popularity data isn't in those responses, so sorting by `popularity` or `artist_popularity` makes extra Last.fm calls (`track.getinfo` and `artist.getinfo`).
- Duplicates are removed before those calls, and results are cached in memory so repeated lookups don't hit Last.fm again.
- Inputs are validated, and errors return structured JSON.
