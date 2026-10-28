def token_overlap(left: str, right: str, *, max_tokens: int = 128) -> int:
    a, b = set(left.casefold().split()[:max_tokens]), set(right.casefold().split()[:max_tokens])
    return 0 if not a and not b else len(a & b) * 10_000 // len(a | b)


def edit_similarity(left: str, right: str, *, max_chars: int = 512) -> int:
    a, b = left.casefold()[:max_chars], right.casefold()[:max_chars]
    if a == b:
        return 10_000
    previous = list(range(len(b) + 1))
    for index, char in enumerate(a, 1):
        current = [index]
        for column, other in enumerate(b, 1):
            current.append(
                min(current[-1] + 1, previous[column] + 1, previous[column - 1] + (char != other))
            )
        previous = current
    maximum = max(len(a), len(b), 1)
    return (maximum - previous[-1]) * 10_000 // maximum
