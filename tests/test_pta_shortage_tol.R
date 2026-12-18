# Modified PTA with a residual-shortage stopping rule.
#   Rscript tests/test_pta_shortage_tol.R

library(dplyr, warn.conflicts = FALSE)
source("main/FSC_component_funcs.R")
source("main/FSC_sim_funcs.R")

failures <- character()
check <- function(cond, label) {
    if (!isTRUE(cond)) {
        failures <<- c(failures, label)
        message("FAIL: ", label)
    } else {
        message("OK: ", label)
    }
}

# A ring of three exporters, so a shortage passed along trade links comes back.
iso <- c("AAA", "BBB", "CCC", "DDD")
E <- matrix(c(
    0, 30, 0, 10,
    0, 0, 30, 10,
    30, 0, 0, 10,
    0, 0, 0, 0
), 4, byrow = TRUE, dimnames = list(iso, iso))
P <- c(AAA = 200, BBB = 200, CCC = 200, DDD = 20)
net <- list(
    P = P, R = c(AAA = 0, BBB = 0, CCC = 0, DDD = 0), E = E,
    dR = c(AAA = 0, BBB = 0, CCC = 0, DDD = 0),
    C = P + colSums(E) - rowSums(E), nc = 4,
    shortage = c(AAA = 0, BBB = 0, CCC = 0, DDD = 0)
)
dP <- c(AAA = -60, BBB = 0, CCC = 0, DDD = 0)

old <- suppressWarnings(sim_cascade_PTA(net, dP, rfrac = 0, verbose = FALSE,
                                        freeze_empty_reserves = FALSE))
again <- suppressWarnings(sim_cascade_PTA(net, dP, rfrac = 0, verbose = FALSE,
                                          freeze_empty_reserves = FALSE, shortage_tol = NULL))
check(isTRUE(all.equal(old$C, again$C)) && isTRUE(all.equal(old$E, again$E)),
      "shortage_tol = NULL keeps the published stopping rule")

new <- sim_cascade_PTA(net, dP, rfrac = 0, kmax = 5000, verbose = FALSE,
                       freeze_empty_reserves = FALSE, shortage_tol = 0.01)
check(isTRUE(new$cascade_converged), "the residual-shortage rule converges")
check(max(pmax(new$shortage, 0)) < 0.01, "no shortage at or above the tolerance is left")
check(abs(sum(net$C) - sum(new$C) - 60) < 0.05, "world use falls by the production loss")
check(all(new$E >= 0) && all(new$C >= -1e-9), "no negative trade or use")
check(sum(new$E[new$E > 1e-9 & E <= 1e-8]) == 0, "no new link is opened")

if (length(failures)) stop(length(failures), " PTA stopping-rule checks failed")
message("All PTA stopping-rule checks passed")
