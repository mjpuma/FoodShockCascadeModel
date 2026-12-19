# Global food vulnerability monitor

[Open the monitor](https://mjpuma.github.io/FoodShockCascadeModel/) · [Refresh history](https://github.com/mjpuma/FoodShockCascadeModel/actions/workflows/monitor.yml)

Run `bash monitor/refresh.sh` from the repository root with curl, Python 3.12 and requirements-annual.txt, R with dplyr, and Node on Linux or macOS. Inputs go under inputs/monitor and the dashboard under site. The Tuesday workflow publishes only after validation. To retry a failure, select Run workflow on master. Check the last successful date on the dashboard.

The latest test fixes production and trade at their last shared annual network and substitutes the most recent common USDA PSD beginning stocks for wheat and milled rice. Market years differ across countries. PSD estimates may be revised. The history uses matching numeric years, reconstructed on every refresh. It does not archive previous estimates. Download sources.json for source URLs, hashes, and timestamps.

The build uses the existing model's country lookup, hub corrections and unreviewed legacy crop factors. It reallocates EU stocks by production, adding Malta and excluding the UK when PSD reports UK stocks separately. Missing rows have zero usable stocks. Countries outside the panel are excluded. Exports above available supply are scaled down iteratively before applying the 2015 bans. This research monitor is separate from the verified annual workbook pipeline.
