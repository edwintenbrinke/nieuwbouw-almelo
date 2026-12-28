#!/bin/bash
# Dubbelklik: opent de site met de knop om bestaande huizen bij te werken
cd "$(dirname "$0")"
(sleep 1; open http://localhost:4350) &
exec python3 sync.py server
