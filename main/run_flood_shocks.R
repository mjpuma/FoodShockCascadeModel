# Run annual flood shocks on each event year's network, not the 2018-2021 mean.
# From the repository root, see docs and set FSC_FLOOD_TABLE explicitly.
# FSC_INPUT_MODE=verified (default) requires a verified package manifest.
# FSC_INPUT_MODE=legacy is an explicit opt-in for reproducing old inputs.
# Quantities are metric tons on the declared commodity basis, never kcal.
# Primary: stock-then-split. Sensitivity: modified PTA. Alpha is 0 or 1.
# Missing reported beginning stocks are counted and treated as zero, not imputed.

suppressPackageStartupMessages(library(dplyr))
source("main/FSC_component_funcs.R")
source("main/FSC_sim_funcs.R")

mode <- Sys.getenv("FSC_INPUT_MODE", "verified")
if (!mode %in% c("verified", "legacy")) stop("FSC_INPUT_MODE must be verified or legacy")
if (mode == "verified" && !nzchar(trimws(Sys.getenv("FSC_RUN_BY")))) {
    stop("Verified mode requires FSC_RUN_BY (the self-reported operator)")
}
missing_stock_policy <- Sys.getenv("FSC_MISSING_STOCKS", if (mode == "verified") "error" else "zero")
if (!missing_stock_policy %in% c("error", "zero")) stop("FSC_MISSING_STOCKS must be error or zero")
shock_path <- Sys.getenv("FSC_FLOOD_TABLE", "")
if (!nzchar(shock_path)) {
    if (mode == "verified") stop("Verified mode requires explicit FSC_FLOOD_TABLE")
    found <- sort(Sys.glob("data/*flood_shock_table*.xlsx"))
    if (length(found) != 1L) stop(
        "Legacy auto-discovery requires exactly one workbook; set FSC_FLOOD_TABLE otherwise"
    )
    shock_path <- found[[1L]]
}
if (!file.exists(shock_path) || dir.exists(shock_path)) stop("Shock workbook does not exist")
shock_name <- basename(shock_path)
annual_dir <- Sys.getenv("FSC_NETWORK_DIR", "outputs/export_for_partners/annual_networks_2002_2024")
if (!dir.exists(annual_dir)) stop("FSC_NETWORK_DIR is not an annual network directory")
annual_dir <- normalizePath(annual_dir, mustWork = TRUE)
out_dir <- Sys.getenv("FSC_OUTPUT_DIR", "")
if (!nzchar(out_dir)) {
    out_dir <- tempfile(
        pattern = paste0(format(Sys.time(), "%Y%m%dT%H%M%S", tz = "UTC"), "-"),
        tmpdir = "outputs/flood_shocks"
    )
}
if (file.exists(out_dir) || dir.exists(out_dir)) stop("FSC_OUTPUT_DIR already exists; choose a new path")

allowed_crops <- c("rice_milled", "wheat", "maize")
product_forms <- c(rice_milled = "milled_rice", wheat = "wheat_grain", maize = "maize_grain")
alphas <- c(0, 1)
rules <- list(
    list(allocation_rule = "stock_then_split", kind = "split"),
    list(allocation_rule = "modified_pta", kind = "pta")
)
split_tol <- 1
split_kmax <- 5000L
# Modified PTA absorbs only cfrac of each shortage per pass, so it needs many
# passes. It now stops on the same 1 t residual-shortage rule as the split,
# not when trade stops changing, which left most of the loss to the final
# closer. 5000 passes is far more than any flood crop-year needs.
pta_kmax <- 5000L
pta_cfrac <- 0.01

provenance <- function(args) {
    tool <- "main/fsc_annual_provenance.py"
    status <- system2("python3", args = shQuote(c(tool, args)))
    if (!identical(status, 0L)) stop("Annual input/provenance check failed")
}

read_csv <- function(path) {
    utils::read.csv(path, stringsAsFactors = FALSE, check.names = FALSE,
                    blank.lines.skip = TRUE, na.strings = c("", "NA"), fileEncoding = "UTF-8")
}

require_columns <- function(frame, required, label) {
    if (anyDuplicated(names(frame))) stop(label, " contains duplicate column names")
    missing <- setdiff(required, names(frame))
    if (length(missing)) stop(label, " is missing columns: ", paste(missing, collapse = ", "))
}

finite_numbers <- function(x, label, allow_blank = FALSE) {
    raw <- as.character(x)
    blank <- is.na(x) | trimws(raw) == ""
    values <- suppressWarnings(as.numeric(raw))
    if (any(!is.finite(values) & !(allow_blank & blank))) {
        stop(label, " must contain finite numbers", if (allow_blank) " or blank cells" else "")
    }
    values[blank] <- NA_real_
    values
}

validate_year <- function(values, label) {
    year <- finite_numbers(values, label)
    if (any(year != trunc(year) | year < 2002 | year > 2024)) {
        stop(label, " must be integer years within the network period 2002-2024")
    }
    as.integer(year)
}

validate_iso <- function(values, label) {
    iso <- as.character(values)
    if (any(is.na(iso) | !grepl("^[A-Z]{3}$", iso))) stop(label, " must be uppercase three-letter country codes")
    iso
}

reject_duplicates <- function(data, cols, label) {
    if (anyDuplicated(data[, cols, drop = FALSE])) stop(label, " has duplicate keys: ", paste(cols, collapse = "/"))
}

validate_shocks <- function(shocks, mode) {
    required <- c("crop", "iso3", "year", "shock_y0_t", "shock_y1_t",
                  "shock_total_t", "production_mt", "capped_at_production")
    if (mode == "verified") required <- c(required, "unit", "product_form")
    require_columns(shocks, required, "Shock table")
    if (!nrow(shocks)) stop("Shock table is empty")
    if (any(!shocks$crop %in% allowed_crops)) stop("Unexpected crop in the shock table")
    shocks$year <- validate_year(shocks$year, "Shock-table year")
    shocks$iso3 <- validate_iso(shocks$iso3, "Shock-table iso3")
    reject_duplicates(shocks, c("crop", "iso3", "year"), "Shock table")
    if ("unit" %in% names(shocks) &&
        any(!shocks$unit %in% c("metric_tons", "metric_tonnes"))) {
        stop("Shock-table unit must be metric_tons (legacy metric_tonnes also accepted)")
    }
    if ("product_form" %in% names(shocks) &&
        any(is.na(shocks$product_form) |
            shocks$product_form != unname(product_forms[shocks$crop]))) {
        stop("Shock-table product_form must match crop (milled_rice, wheat_grain, maize_grain)")
    }
    for (field in c("shock_y0_t", "shock_y1_t", "shock_total_t", "production_mt")) {
        shocks[[field]] <- finite_numbers(shocks[[field]], paste("Shock-table", field))
        if (any(shocks[[field]] < 0)) stop(field, " must be nonnegative metric tons")
    }
    cap <- tolower(trimws(as.character(shocks$capped_at_production)))
    if (any(!cap %in% c("true", "false", "1", "0", "yes", "no"))) {
        stop("capped_at_production must be explicitly true or false")
    }
    shocks$capped_at_production <- cap %in% c("true", "1", "yes")
    if (any(abs(shocks$shock_y0_t + shocks$shock_y1_t - shocks$shock_total_t) > 0.2)) {
        stop("shock_total_t is not the sum of y0 and y1 (within the 0.2 t rounding tolerance)")
    }
    if (any(shocks$shock_total_t > shocks$production_mt + 1e-6)) {
        stop("Applied loss exceeds workbook production")
    }
    if (any(shocks$capped_at_production &
            abs(shocks$shock_total_t - shocks$production_mt) > 0.2)) {
        stop("A capped loss must equal workbook production within 0.2 t")
    }
    shocks
}

message("Reading explicitly recorded shock workbook (", mode, "): ", shock_name)
shock_csv <- tempfile(fileext = ".csv")
workbook_sha <- tempfile()
provenance(c("workbook-csv", shock_path, shock_csv, workbook_sha))
shocks <- validate_shocks(read_csv(shock_csv), mode)
unlink(shock_csv)

# Only these crops are read and consumed. A change to any of their three files
# invalidates a verified input package even if just one crop-year is requested.
crops <- sort(unique(shocks$crop))
crop_arg <- paste(crops, collapse = ",")
preflight <- tempfile(fileext = ".json")
window_path <- tempfile()
provenance(c("preflight", mode, shock_path, annual_dir, crop_arg, preflight,
             "--workbook-sha-file", workbook_sha, "--window-file", window_path))
window <- scan(window_path, what = integer(), quiet = TRUE)
unlink(c(workbook_sha, window_path))
if (length(window) != 2L || any(shocks$year < window[1L] | shocks$year > window[2L])) {
    stop("Shock year is outside the declared annual package range")
}

read_annual <- function(crop) {
    name <- function(kind) file.path(annual_dir, sprintf("%s_%s_%d_%d_mt.csv", crop, kind, window[1L], window[2L]))
    list(
        production = read_csv(name("production")),
        reserves = read_csv(name("reserves")),
        trade = read_csv(name("bilateral_trade"))
    )
}

validate_network <- function(bundle, crop) {
    specs <- list(
        production = list(keys = c("iso3", "year"), value = "production_mt"),
        reserves = list(keys = c("iso3", "year"), value = "beginning_stocks_mt"),
        trade = list(keys = c("exporter_iso3", "importer_iso3", "year"), value = "trade_mt_net")
    )
    for (kind in names(specs)) {
        spec <- specs[[kind]]
        frame <- bundle[[kind]]
        label <- paste(crop, kind)
        require_columns(frame, c(spec$keys, spec$value), label)
        frame$year <- validate_year(frame$year, paste(label, "year"))
        if (any(frame$year < window[1L] | frame$year > window[2L])) {
            stop(label, " contains rows outside the declared annual package range")
        }
        for (field in setdiff(spec$keys, "year")) {
            frame[[field]] <- validate_iso(frame[[field]], paste(label, field))
        }
        reject_duplicates(frame, spec$keys, label)
        frame[[spec$value]] <- finite_numbers(frame[[spec$value]], paste(label, spec$value),
                                              allow_blank = kind == "reserves")
        if (any(frame[[spec$value]] < 0, na.rm = TRUE)) stop(label, " contains negative quantities")
        if (kind == "trade" && any(frame$exporter_iso3 == frame$importer_iso3)) {
            stop(label, " contains self-trade")
        }
        bundle[[kind]] <- frame
    }
    bundle
}

# Compare each workbook row to the exact crop-country-year network production.
# The 1 t alignment allowance is for workbook rounding, not a licence to
# silently cap the actual simulated loss to a different amount.
validate_shock_alignment <- function(shocks, bundles) {
    for (i in seq_len(nrow(shocks))) {
        row <- shocks[i, ]
        prod <- bundles[[row$crop]]$production
        match <- prod$iso3 == row$iso3 & prod$year == row$year
        if (sum(match) != 1L) stop("No unique network production for ", row$crop, "/", row$iso3, "/", row$year)
        expected <- prod$production_mt[match]
        if (abs(expected - row$production_mt) > 1) {
            stop("Shock-table production does not match annual network: ", row$crop, "/", row$iso3, "/", row$year)
        }
        if (row$shock_total_t > expected + 1e-6) {
            stop("Applied loss exceeds network production: ", row$crop, "/", row$iso3, "/", row$year)
        }
    }
}

validate_network_year <- function(bundle, crop, year, mode) {
    prod <- bundle$production[bundle$production$year == year, , drop = FALSE]
    res <- bundle$reserves[bundle$reserves$year == year, , drop = FALSE]
    trade <- bundle$trade[bundle$trade$year == year, , drop = FALSE]
    label <- paste(crop, year)
    if (!nrow(prod)) stop("No production rows for ", label)
    out <- setdiff(c(trade$exporter_iso3, trade$importer_iso3), prod$iso3)
    if (length(out)) stop("Trade countries without production-network rows for ", label, ": ",
                          paste(sort(unique(out)), collapse = ", "))
    out <- setdiff(res$iso3, prod$iso3)
    if (length(out) && mode == "verified") {
        stop("Stock countries without production-network rows for ", label, ": ",
             paste(sort(unique(out)), collapse = ", "))
    }
    sum(is.na(res$beginning_stocks_mt[match(prod$iso3, res$iso3)]))
}

build_year_network <- function(bundle, year) {
    prod <- bundle$production[bundle$production$year == year, , drop = FALSE]
    res <- bundle$reserves[bundle$reserves$year == year, , drop = FALSE]
    trade <- bundle$trade[bundle$trade$year == year, , drop = FALSE]
    iso <- sort(unique(prod$iso3))
    P <- setNames(prod$production_mt, prod$iso3)[iso]
    P[!is.finite(P)] <- 0
    stock <- res$beginning_stocks_mt
    stock[!is.finite(stock)] <- 0
    names(stock) <- res$iso3
    R <- stock[iso]
    R[!is.finite(R)] <- 0
    E <- matrix(0, length(iso), length(iso), dimnames = list(iso, iso))
    keep <- trade$exporter_iso3 %in% iso & trade$importer_iso3 %in% iso
    trade <- trade[keep, , drop = FALSE]
    if (nrow(trade)) {
        summed <- aggregate(trade_mt_net ~ exporter_iso3 + importer_iso3, trade, sum)
        ri <- match(summed$exporter_iso3, iso)
        ci <- match(summed$importer_iso3, iso)
        E[cbind(ri, ci)] <- summed$trade_mt_net
    }
    diag(E) <- 0
    C <- as.numeric(P + colSums(E) - rowSums(E))
    names(C) <- iso
    list(
        P = P, R = R, E = E, C = C,
        dR = setNames(rep(0, length(iso)), iso),
        shortage = setNames(rep(0, length(iso)), iso),
        nc = length(iso), iso = iso
    )
}

bundles <- setNames(lapply(crops, function(crop) validate_network(read_annual(crop), crop)), crops)
validate_shock_alignment(shocks, bundles)

run_one <- function(net, dP, alpha, kind) {
    warns <- character()
    result <- withCallingHandlers(
        if (kind == "split") {
            sim_cascade_split(net, dP, rfrac = alpha, tol = split_tol, kmax = split_kmax, verbose = FALSE)
        } else {
            sim_cascade_PTA(
                net, dP, rfrac = alpha, cfrac = pta_cfrac, kmax = pta_kmax,
                verbose = FALSE, freeze_empty_reserves = FALSE,
                shortage_tol = split_tol
            )
        },
        warning = function(w) {
            warns <<- c(warns, conditionMessage(w))
            invokeRestart("muffleWarning")
        }
    )
    list(net = result, warnings = warns)
}

summarize <- function(net, final, dP, alpha, shocked) {
    C0_raw <- as.numeric(net$C)
    C1_raw <- as.numeric(final$C[net$iso])
    names(C0_raw) <- net$iso
    names(C1_raw) <- net$iso
    C0 <- pmax(C0_raw, 0)
    C1 <- pmax(C1_raw, 0)
    loss <- pmax(C0 - C1, 0)
    P0 <- as.numeric(net$P)
    P1 <- as.numeric(final$P[net$iso])
    dR <- as.numeric(final$dR[net$iso])
    E1 <- final$E
    dimnames(E1) <- dimnames(net$E)
    R_open <- alpha * pmax(as.numeric(net$R), 0)
    R_final <- pmax(as.numeric(final$R[net$iso]), 0)
    drawn <- R_open - R_final
    names(drawn) <- net$iso
    direct <- loss[shocked]
    data.frame(
        production_loss_mt = -sum(dP),
        net_consumption_change_mt = sum(C1_raw - C0_raw),
        world_consumption_loss_mt = sum(loss),
        direct_consumption_loss_mt = sum(direct),
        direct_loss_share = if (sum(loss) > 0) sum(direct) / sum(loss) else NA_real_,
        abroad_consumption_loss_mt = sum(loss) - sum(direct),
        reserve_draw_mt = sum(pmax(drawn, 0)),
        direct_reserve_draw_mt = sum(pmax(drawn[shocked], 0)),
        stock_change_mt = sum(dR),
        mass_gap_mt = sum(C1_raw - C0_raw) - sum(P1 - P0) + sum(dR),
        neg_production = sum(P1 < -1e-6),
        neg_reserves = sum(R_final < -1e-6),
        neg_trade = sum(E1 < -1e-6),
        neg_use = sum(C1_raw < -1 & C0_raw >= -1),
        new_links = as.integer(sum(net$E <= 1e-8 & E1 > 1)),
        reserve_overdraw = isTRUE(any(drawn > R_open + 1e-2)),
        max_remaining_shortage_mt = max(pmax(final$shortage, 0)),
        iterations = as.integer(final$cascade_iterations),
        converged = isTRUE(final$cascade_converged),
        stringsAsFactors = FALSE
    )
}

rows <- list()
country_rows <- list()
edge_rows <- list()
pairs <- unique(shocks[, c("crop", "year")])
pairs <- pairs[order(pairs$crop, pairs$year), ]
# Check every requested baseline before running any solver. Report the actual
# deficit and ingredients rather than hiding it with a clamp or balancing flow.
baseline_checks <- lapply(seq_len(nrow(pairs)), function(i) {
    crop <- pairs$crop[i]
    year <- pairs$year[i]
    missing_stocks <- validate_network_year(bundles[[crop]], crop, year, mode)
    net <- build_year_network(bundles[[crop]], year)
    if (any(!is.finite(net$C))) stop("Non-finite implied baseline domestic use for ", crop, " ", year)
    negative <- which(net$C < -1)
    if (length(negative)) {
        negative <- negative[order(net$C[negative], names(net$C)[negative])]
        details <- sprintf("%s %d %s: P %.3f + I %.3f - E %.3f = %.3f",
                           crop, year, net$iso[negative], net$P[negative],
                           colSums(net$E)[negative], rowSums(net$E)[negative], net$C[negative])
    } else {
        details <- character()
    }
    list(missing_stocks = missing_stocks, deficits = details)
})
deficits <- unlist(lapply(baseline_checks, function(check) check$deficits), use.names = FALSE)
if (length(deficits) && mode == "verified") {
    stop("Negative implied baseline domestic use below -1 t for ", length(deficits),
         " country/crop/years (metric tons): ", paste(head(deficits, 8L), collapse = "; "),
         if (length(deficits) > 8L) "; additional rows not shown",
         ". Reconcile production and trade before a verified run. See main/audit_baseline.py.")
}
for (i in seq_len(nrow(pairs))) {
    missing_stocks <- baseline_checks[[i]]$missing_stocks
    if (missing_stocks && missing_stock_policy == "error") {
        stop(pairs$crop[i], " ", pairs$year[i], ": missing beginning stocks for ", missing_stocks,
             " countries; supply them or explicitly select FSC_MISSING_STOCKS=zero")
    }
}
message(sprintf("Crop-years: %d. Rules: 2. Alpha: 0 and 1.", nrow(pairs)))
for (i in seq_len(nrow(pairs))) {
    crop <- pairs$crop[i]
    year <- pairs$year[i]
    block <- shocks[shocks$crop == crop & shocks$year == year, ]
    missing_stocks <- baseline_checks[[i]]$missing_stocks
    net <- build_year_network(bundles[[crop]], year)
    negative_baseline_use <- length(baseline_checks[[i]]$deficits)
    dP <- setNames(rep(0, net$nc), net$iso)
    present <- block$iso3 %in% net$iso
    if (!all(present)) stop("Missing country in ", crop, " ", year)
    dP[block$iso3] <- -block$shock_total_t
    for (alpha in alphas) {
        for (rule in rules) {
            message(sprintf("%s %s alpha %s %s", crop, year, alpha, rule$allocation_rule))
            ran <- run_one(net, dP, alpha, rule$kind)
            final <- ran$net
            summary_row <- data.frame(
                crop = crop,
                year = year,
                baseline = sprintf("year_%s", year),
                allocation_rule = rule$allocation_rule,
                alpha = alpha,
                policy_variant = "production_only",
                shock_source = shock_name,
                input_mode = mode,
                missing_beginning_stock_countries = missing_stocks,
                baseline_negative_use_countries = negative_baseline_use,
                network_countries = net$nc,
                n_shocked_countries = nrow(block),
                shock_y0_mt = sum(block$shock_y0_t),
                shock_y1_mt = sum(block$shock_y1_t),
                n_capped = sum(as.logical(block$capped_at_production)),
                n_warnings = length(ran$warnings),
                warning_text = if (length(ran$warnings)) paste(unique(ran$warnings), collapse = " | ") else "",
                stringsAsFactors = FALSE
            )
            rows[[length(rows) + 1L]] <- cbind(summary_row, summarize(net, final, dP, alpha, block$iso3))
            C0_raw <- as.numeric(net$C)
            C1_raw <- as.numeric(final$C[net$iso])
            names(C0_raw) <- net$iso
            names(C1_raw) <- net$iso
            loss <- pmax(pmax(C0_raw, 0) - pmax(C1_raw, 0), 0)
            R0 <- pmax(as.numeric(net$R), 0)
            names(R0) <- net$iso
            R_final <- pmax(as.numeric(final$R[net$iso]), 0)
            drawn <- pmax(alpha * R0 - R_final, 0)
            names(drawn) <- net$iso
            dP_here <- -dP
            keep <- which(loss > 1000 | drawn > 1000 | net$iso %in% block$iso3)
            use_pos <- pmax(C0_raw[keep], 0)
            country_rows[[length(country_rows) + 1L]] <- data.frame(
                crop = crop, year = year, allocation_rule = rule$allocation_rule,
                alpha = alpha, iso3 = net$iso[keep],
                directly_shocked = net$iso[keep] %in% block$iso3,
                production_mt = as.numeric(net$P[net$iso[keep]]),
                production_loss_mt = as.numeric(dP_here[net$iso[keep]]),
                beginning_stocks_mt = as.numeric(R0[keep]),
                baseline_use_mt = as.numeric(C0_raw[keep]),
                stu_network = ifelse(use_pos > 1, as.numeric(R0[keep]) / use_pos, NA_real_),
                consumption_loss_mt = as.numeric(loss[keep]),
                reserve_draw_mt = as.numeric(drawn[keep]),
                stringsAsFactors = FALSE
            )
            E1 <- final$E
            dimnames(E1) <- dimnames(net$E)
            changed <- which(abs(net$E - E1) > 1000, arr.ind = TRUE)
            if (nrow(changed)) {
                edge_rows[[length(edge_rows) + 1L]] <- data.frame(
                    crop = crop, year = year, allocation_rule = rule$allocation_rule,
                    alpha = alpha,
                    exporter_iso3 = rownames(net$E)[changed[, 1]],
                    importer_iso3 = colnames(net$E)[changed[, 2]],
                    trade_t0_mt = net$E[changed],
                    trade_t1_mt = E1[changed],
                    export_cut_mt = net$E[changed] - E1[changed],
                    stringsAsFactors = FALSE
                )
            }
        }
    }
}

summary_df <- do.call(rbind, rows)
country_df <- do.call(rbind, country_rows)
edge_df <- if (length(edge_rows)) do.call(rbind, edge_rows) else data.frame(
    crop = character(), year = integer(), allocation_rule = character(), alpha = numeric(),
    exporter_iso3 = character(), importer_iso3 = character(), trade_t0_mt = numeric(),
    trade_t1_mt = numeric(), export_cut_mt = numeric()
)
primary <- summary_df[summary_df$allocation_rule == "stock_then_split", , drop = FALSE]
if (mode == "verified" && any(!primary$converged | primary$neg_production > 0 |
        primary$neg_reserves > 0 | primary$neg_trade > 0 | primary$neg_use > 0 |
        primary$new_links > 0 | primary$reserve_overdraw |
        abs(primary$mass_gap_mt) > split_tol * primary$network_countries + 1e-5)) {
    stop("Verified run did not pass primary convergence and physical-balance checks; no outputs published")
}
if (!dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)) {
    stop("Cannot create a new FSC_OUTPUT_DIR (existing or not writable)")
}
write.csv(summary_df, file.path(out_dir, "flood_shock_summary.csv"), row.names = FALSE)
write.csv(country_df, file.path(out_dir, "flood_shock_countries.csv"), row.names = FALSE)
write.csv(edge_df, file.path(out_dir, "flood_shock_edges.csv"), row.names = FALSE)
write.csv(shocks, file.path(out_dir, "shock_table_used.csv"), row.names = FALSE)

# Do not add metric tons across crops or add independent shock years into a single
# impact. The country and edge CSVs are diagnostic when a rule did not converge.
# Only converged, individually labeled cases get substantive estimates here.
case_lines <- c(
    "| Crop | Year | Rule | Stock fraction | Status | Production loss (t) | Domestic-use loss (t) | Stocks drawn (t) |",
    "|---|---:|---|---:|---|---:|---:|---:|"
)
for (i in seq_len(nrow(summary_df))) {
    row <- summary_df[i, ]
    status <- if (row$converged) "Converged" else "Diagnostic only (not converged)"
    loss <- if (row$converged) sprintf("%.3f", row$world_consumption_loss_mt) else "—"
    stocks <- if (row$converged) sprintf("%.3f", row$reserve_draw_mt) else "—"
    case_lines <- c(case_lines, sprintf("| %s | %d | %s | %.0f | %s | %.3f | %s | %s |",
                                      row$crop, row$year, row$allocation_rule, row$alpha,
                                      status, row$production_loss_mt, loss, stocks))
}
note <- c(
    "# Annual flood-shock simulations",
    "",
    sprintf("Input mode: %s. See run_manifest.json for the actual workbook basename and checksum.", mode),
    "All quantities are metric tons (including CSV columns ending in _mt), not million metric tons (MMT) or kcal. The annual runner does not apply food-composition factors.",
    "",
    sprintf("Each crop-year uses its own production, trade_mt_net, and reported beginning stocks. Missing-stock policy: %s. Imputed stocks are never used. Stock fraction 0 permits no draws; 1 permits draws from available beginning stocks. No price step or export ban is enabled.", missing_stock_policy),
    "",
    "Stock-then-split is primary. Modified PTA is a sensitivity. No results are pooled across crops, years, or reserve assumptions. Losses in domestic use are model quantities, not household intake.",
    "",
    case_lines,
    "",
    "Do not use any nonconverged sensitivity output for estimates, shares, or country rankings. Diagnostic CSV rows carry a convergence flag.",
    "",
    sprintf("Primary outcomes converged in %d/%d cases. Largest absolute world balance gap in those stock-then-split diagnostics: %.3f metric tons.",
            sum(primary$converged), nrow(primary), max(abs(primary$mass_gap_mt))),
    sprintf("Rows marked capped in this workbook: %d. The model does not infer missing cap information.", sum(shocks$capped_at_production)),
    ""
)
writeLines(note, file.path(out_dir, "FLOOD_SHOCK_RUNS.md"))
provenance(c("finalize", mode, shock_path, annual_dir, crop_arg, preflight, out_dir,
             R.version.string, as.character(utils::packageVersion("dplyr")), missing_stock_policy))
unlink(preflight)
message("Wrote ", file.path(out_dir, "run_manifest.json"))
