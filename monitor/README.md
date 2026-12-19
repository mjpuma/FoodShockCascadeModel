# Global food vulnerability monitor

[Open the monitor](https://mjpuma.github.io/FoodShockCascadeModel/) · [Refresh history](https://github.com/mjpuma/FoodShockCascadeModel/actions/workflows/monitor.yml)

Run `bash monitor/refresh.sh` from the repository root with curl, Python 3.12 and requirements-annual.txt, R with dplyr, and Node on Linux or macOS. Inputs go under inputs/monitor and the dashboard under site. The Tuesday workflow publishes only after validation. To retry a failure, select Run workflow on master. Check the last successful date on the dashboard.

The latest test fixes production and trade at their last shared annual network and substitutes the most recent common USDA PSD beginning stocks for wheat and milled rice. Market years differ across countries. PSD estimates may be revised. The history uses matching numeric years, reconstructed on every refresh. It does not archive previous estimates. Download sources.json for source URLs, hashes, and timestamps.

The build uses the existing model's country lookup, hub corrections and unreviewed legacy crop factors. It reallocates EU stocks by production, adding Malta and excluding the UK when PSD reports UK stocks separately. Missing rows have zero usable stocks. Countries outside the panel are excluded. Exports above available supply are scaled down iteratively before applying the 2015 bans. This research monitor is separate from the verified annual workbook pipeline.

## Map

The map shows the share of domestic crop use lost, calculated before rounding. Change compares two shares in percentage points. Values below one tonne of baseline use are excluded. The historical Netherlands Antilles series remains selectable without a modern polygon. Small territories use dots. Boundaries are from [Natural Earth 1:50m Admin 0](https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_50m_admin_0_countries.geojson), projected with D3 Equal Earth. The inline SVG uses model codes ARB, SSD and PSE for ABW, SDS and PSX. The build checks map coverage before publication.
