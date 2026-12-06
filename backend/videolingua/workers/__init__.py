"""Standalone worker scripts for local models.

Each worker is run as ``python <worker>.py input.json output.json`` so it can live in a
separate virtual environment (IndicTrans2 needs different library versions than XTTS) and so
model memory is released when the job's stage finishes. Workers only import the standard
library and their own model libraries, never the ``videolingua`` package.
"""
