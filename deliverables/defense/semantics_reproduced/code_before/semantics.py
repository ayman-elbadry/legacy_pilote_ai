def split_bill(total, people):
    # Business contract: integer currency units, round down as in Python 2.
    return total / people


def label(value):
    return unicode(value)
