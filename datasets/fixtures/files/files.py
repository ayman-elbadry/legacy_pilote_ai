def normalized_lines(text):
    return filter(None, [line.strip() for line in text.splitlines()])


def count_lines(text):
    return len(normalized_lines(text))
