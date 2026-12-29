"""Fetch one explicitly authorized HTTPS metrics manifest without credentials."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit
import urllib.request
from library import references


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def research(url, folder):
    parts = urlsplit(url)
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password:
        raise ValueError('Use an HTTPS feed without login credentials')
    with urllib.request.build_opener(NoRedirect).open(url, timeout=15) as response:
        blob = response.read(2_000_001)
    if len(blob)>2_000_000:
        raise ValueError('Feed too large')
    rows = list(references(json.loads(blob)))
    folder.mkdir(parents=True)
    data = folder/'references.json'
    data.write_text(json.dumps(rows,indent=2))
    report = subprocess.check_output([sys.executable,'scripts/outlier_report.py',data])
    (folder/'outliers.json').write_bytes(report)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--authorized-feed',required=True)
    p.add_argument('folder',type=Path)
    args = p.parse_args()
    research(args.authorized_feed,args.folder)
