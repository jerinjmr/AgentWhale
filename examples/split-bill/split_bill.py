"""Distribute whole cents in the order people joined."""
import argparse


def split(cents: int, people: int) -> list[int]:
    if cents < 0 or people < 1:
        raise ValueError("Use nonnegative cents and at least one person")
    share, extra = divmod(cents, people)
    return [share + 1] * extra + [share] * (people - extra)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cents", type=int)
    parser.add_argument("people", type=int)
    args = parser.parse_args()
    try:
        print(*split(args.cents, args.people))
    except ValueError as error:
        parser.error(str(error))
