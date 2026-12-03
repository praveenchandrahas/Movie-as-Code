"""Print a film's timeline: scenes, frames, joins.   usage: python -m movie_as_code.film_describe FILM"""
import sys

from . import film

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(film.load(sys.argv[1]).TL.describe())
