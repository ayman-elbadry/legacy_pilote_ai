import ConfigParser
import Queue
from StringIO import StringIO


def parse_config(text):
    config = ConfigParser.ConfigParser()
    config.readfp(StringIO(text))
    return config.get('app', 'name')


def queue_value(value):
    pending = Queue.Queue()
    pending.put(value)
    return pending.get()
