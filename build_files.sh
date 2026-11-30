#!/bin/bash
set -e

npm install
npm run build:css

python3 -m pip install -r requirements.txt
python3 manage.py collectstatic --noinput
