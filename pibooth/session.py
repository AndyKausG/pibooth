# -*- coding: utf-8 -*-

"""Shooting session: all the captures taken in a row by the same guests."""

import uuid
from datetime import datetime


class Session(object):

    """A shooting session.

    A session starts with the first capture and ends when the final picture
    is built (or when an error occurs). In the session mode, the guests take
    as many captures as they want (up to ``max_captures``). In the fixed mode,
    a session holds the captures of one sequence.

    :attr id: unique and unguessable identifier (hexadecimal string, 128 bits)
    :type id: str
    :attr started: date and time of the session start
    :type started: :py:class:`datetime.datetime`
    :attr captures_count: number of captures taken during the session
    :type captures_count: int
    :attr max_captures: maximum number of captures (``None`` if no limit)
    :type max_captures: int
    :attr closed: True when the session is finished
    :type closed: bool
    :attr aborted: True when the session was closed because of an error
    :type aborted: bool
    :attr url: address where the guests get the pictures of the session, set
               by the plugin publishing them (``None`` if not published)
    :type url: str
    """

    def __init__(self, max_captures=None):
        self.id = uuid.uuid4().hex
        self.started = datetime.now()
        self.captures_count = 0
        self.max_captures = max_captures
        self.closed = False
        self.aborted = False
        self.url = None

    def __repr__(self):
        return "Session({}, captures={}, closed={})".format(self.id, self.captures_count, self.closed)

    def add_capture(self):
        """Count a new capture.
        """
        if self.closed:
            raise RuntimeError("Can not add a capture to the closed session {}".format(self.id))
        self.captures_count += 1

    @property
    def is_full(self):
        """Return True if no more capture can be taken.
        """
        return self.max_captures is not None and self.captures_count >= self.max_captures

    def close(self, aborted=False):
        """Finish the session.

        :param aborted: True if the session is closed because of an error
        :type aborted: bool
        """
        self.closed = True
        self.aborted = aborted


def pick_captures(captures, maximum=4):
    """Return at most ``maximum`` captures, spread evenly over the session
    (the first and the last captures are always kept).

    :param captures: captures in the order they were taken
    :type captures: list
    :param maximum: maximum number of captures to return
    :type maximum: int
    :return: the picked captures, in the order they were taken
    :rtype: list
    """
    if maximum < 1:
        raise ValueError("At least one capture shall be picked, not {}".format(maximum))
    captures = list(captures)
    if len(captures) <= maximum:
        return captures
    if maximum == 1:
        return [captures[-1]]
    step = (len(captures) - 1) / (maximum - 1)
    return [captures[round(i * step)] for i in range(maximum)]
