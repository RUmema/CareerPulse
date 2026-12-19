"""Run the analytics pipeline; open the dashboard with --open."""
from analysis import run,ROOT
import sys,webbrowser
if __name__=='__main__':
    run()
    if '--open' in sys.argv:webbrowser.open((ROOT/'dashboard.html').as_uri())
