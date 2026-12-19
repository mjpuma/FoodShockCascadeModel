# Run Rscript monitor/run.R after network.py
library(dplyr)
source("main/FSC_component_funcs.R")
source("main/FSC_sim_funcs.R")
for (expr in parse("main/run_flood_shocks.R"))
  if (identical(expr[[2]], quote(build_year_network))) eval(expr)
root <- "outputs/export_for_partners"
lookup <- read.csv(file.path(root,"country_lookup_ISO3_FAO.csv"))
base <- "inputs/monitor"
years <- scan(file.path(base,"years.txt"),quiet=TRUE)
end <- years[1]
latest <- years[2]
rows <- list()
for (crop in c("wheat","rice_milled")) {
  wheat <- crop=="wheat"
  scenario <- if(wheat) "europe_wheat_1816" else "asia_rice_1876"
  bans <- read.csv(paste0("erl2015/scenarios/",scenario,".csv"),comment.char="#")
  bans <- subset(bans,!m49 %in% c(58,200))
  targets <- lookup$iso3[match(bans$m49,lookup$m49)]
  print(targets)
  read <- function(kind) read.csv(file.path(base,paste0(crop,"_",kind,".csv")))
  bundle <- list(production=read("production"),reserves=read("reserves"),trade=read("bilateral_trade"))
  rows[[crop]] <- parallel::mclapply(unique(c(2002:end,latest)), function(vintage) {
    year <- min(vintage,end)
    stocks <- bundle$reserves[bundle$reserves$year==vintage,]
    stocks$year <- year
    bundle$reserves <- stocks
    out <- list()
    n <- build_year_network(bundle,year)
    stopifnot(all(targets %in% n$iso),all(bans$ban_fraction==1))
    raw <- rowSums(n$E)
    for(i in 1:100) {
      exports <- rowSums(n$E)
      available <- n$P + colSums(n$E)
      if(max(exports-available)<1e-7) break
      n$E <- n$E * pmin(1,available/pmax(exports,1e-12))
    }
    n$C <- n$P + colSums(n$E)-rowSums(n$E)
    stopifnot(min(n$C)>-1e-6)
    freeze <- setNames(n$iso %in% targets,n$iso)
    b <- apply_export_bans(n$E,n$R,freeze*1)
    s <- n
    s$E <- b$E
    s$R <- b$reserves
    s$dR <- b$removed
    for(alpha in c(.5,0,1)) {
      f <- sim_cascade_PTA(s,n$P*0,alpha,kmax=5000,verbose=FALSE,
        trade_freeze=freeze,freeze_empty_reserves=FALSE,shortage_tol=1)
      gap <- max(abs(f$C-get_supply(f)))
      if(!f$cascade_converged || gap>1) print(list(crop,year,alpha,gap))
      stopifnot(max(f$E[freeze,])==0,min(f$E)>=0,min(f$C)>=0)
      idx <- match(n$iso,stocks$iso3)
      out[[length(out)+1]] <- data.frame(crop,year,vintage,alpha,iso=n$iso,
        stock_mt=n$R,stock_status=stocks$psd_status[idx],
        country=lookup$country_name[match(n$iso,lookup$iso3)],ban=freeze,
        correction=raw-rowSums(n$E),exports=rowSums(n$E),blocked=b$removed,
        direct=colSums(n$E-b$E),use=n$C,loss=pmax(0,n$C-f$C),
        final_exports=rowSums(f$E),gap,converged=f$cascade_converged)
    }
    do.call(rbind,out)
  },mc.cores=4L)
  stopifnot(all(vapply(rows[[crop]],is.data.frame,logical(1))))
}
write.csv(do.call(rbind,c(rows[[1]],rows[[2]])),"site/results.csv",row.names=FALSE)
