set -euo pipefail
python3 monitor/download.py
python3 monitor/prepare.py
python3 monitor/network.py
Rscript monitor/run.R
python3 monitor/build.py
node --check site/app.js
