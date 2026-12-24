"""The Geography of Thought: an offline cinematic renderer for ThoughtMap data."""
from pathlib import Path
import json
ROOT = Path(__file__).resolve().parent.parent
DATA, BUILD, OUT, CONF = ROOT/'data', ROOT/'build', ROOT/'output', ROOT/'config'

def film_config():
    return json.loads((CONF/'film.json').read_text('utf8'))
