#!/bin/bash
cd "$(dirname "$0")" || exit 1
python3 atelier.py || { echo "Installez Python 3.11 ou plus récent depuis https://www.python.org/downloads/"; read -r; }
