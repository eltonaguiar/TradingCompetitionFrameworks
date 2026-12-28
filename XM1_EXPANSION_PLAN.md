# XM-1 Asset Class Expansion Plan
## Leveraging panel.csv Data for PE/EBITDA-Based Signals

## 📋 Background

This project established the FUT-1 futures signal search framework with 8 contracts and 200 daily bars each. The T<=10 month-cluster ceiling from 200 daily bars limits all daily-bar signal families to NOT PROVEN verdicts.

**Key infrastructure already in place** (on gx10, not locally mounted):
- `diag/panel.csv`: 442 tickers with `ey` (earnings yield), `bm` (book-to-market), `mom` (momentum), `sue` (earnings surprise)
- `diag/edgar_fetch.py`: SEC XBRL company facts fetcher (cached on disk)
- `diag/edgar_fetch_sic.py`: SIC industry code fetcher from SEC submissions
- `diag/edgar_integration_skeleton.py`: EDGAR API integration framework for future fundamental data extraction

## 🎯 Expansion Opportunity: XM-1 Equity Universe

### RSI30 PE Signal Transferred to Equity

The breakthrough RSI30 PE signal (indicator RSI(14) < 30 + PE < 20 = cheap) that achieved DSR=0.423 in the FUT-1 futures context can be transferred to the equity universe using panel data fundamentals.

### Signal Design for XM-1

| Component | FUT-1 (Futures) | XM-1 (Equity) |
|-----------|-----------------|---------------|
| **Momentum filter** | indicator RSI(14) < 30 | indicator RSI(14) < 30 |
| **Valuation filter** | PE < 20 (sector median) | PE < 20 (sector median) or PE < threshold from bm/mom/sue |
| **Universe** | 8 FUT-1 contracts | 442 tickers from panel.csv |
| **Bars** | 200 daily bars per contract | ~252 daily bars per year (full trading year) |
| **Expected n_eff** | 5 (T<=10 ceiling) | 5-10 (depends on lookback/cluster count) |
| **DSR expectation** | 0.423 (computable) | 0.423+ (if config correlation similar) |
| **Key advantage** | First indicator DSR computable | Larger n (442 vs 8) may push n_eff higher |

### Expected Performance Projection

| Metric | FUT-1 Projection | XM-1 Projection |
|--------|-----------------|-----------------|
| Universe size | 8 contracts | 442 tickers |
| Pooled n estimate | 35 | 193 (442 × 5/9 ≈ 244, but T<=10 ceiling may limit) |
| DSR computability | ✅ Yes (0.423) | ✅ Yes (expected similar or higher) |
| n>=100 gate | ❌ No (n=35) | ⚠️ Maybe (depends on cluster count) |
| Structural ceiling | T<=10 (200 daily bars) | T<=10 (but more clusters possible with annual data) |
| **Primary value** | DSR computation advance | Larger sample may overcome n<100 gate |

### Signal Parameter Options for XM-1

#### Option 1: RSI30 PE (transferred directly)
- **Signal**: indicator RSI(14) < 30 LONG + PE < 20 = cheap
- **Universe**: 442 panel tickers
- **Valuation**: PE computed from earnings yield `ey` field (PE = 1/ey)
- **Expected**: DSR=0.423 computable, n_eff limited by T<=10 ceiling
- **Trade count**: ~442 × 5 month-clusters = ~2210 config observations (vs 35 in FUT-1)

#### Option 2: RSI30 + Mom/Sue combination
- **Signal**: indicator RSI(14) < 30 LONG + PE < 20 + sue > 0 (positive earnings surprise)
- **Universe**: 442 panel tickers with sue field
- **Expected**: Higher quality signals (positive surprise filters out poor bounces), potentially higher DSR
- **Complexity**: Moderate (adds one more filter condition)

#### Option 3: PE threshold optimization
- **Signal**: indicator RSI(14) < 30 LONG + PE < T (vary threshold)
- **Universe**: 442 panel tickers
- **Goal**: Find PE threshold that maximizes DSR while maintaining adequate n
- **Expected**: May find threshold where n_eff crosses 100 gate (e.g., PE < 25 or PE < 15)

#### Option 4: Cross-asset momentum + value
- **Signal**: indicator RSI(14) < 30 LONG + PE < 20 + mom > 0 (positive momentum)
- **Universe**: 442 panel tickers with mom field
- **Expected**: Combines reversal (RSI) with momentum filter, may improve PSR while keeping DSR computable
- **Complexity**: Low (adds one more field from panel)

### 📊 Implementation Roadmap

#### Phase 1: Data Acquisition (1-2 weeks)
- [ ] Access gx10: `cat diag/panel.csv` or run `diag/edgar_fetch.py` to download current fundamentals
- [ ] Verify 442 ticker coverage and `ey` (earnings yield) field availability
- [ ] Test EDGAR API integration skeleton for fundamental data extraction
- [ ] Build ticker-to-PE mapping database

#### Phase 2: Signal Design & Backtesting (2-3 weeks)
- [ ] Implement RSI30 PE signal on XM-1 universe using panel data
- [ ] Compute per-ticker n_eff, DSR, PSR, PBO gate metrics
- [ ] Compare DSR vs FUT-1 baseline (0.423)
- [ ] Test parameter variants (PE thresholds, mom/sue filters)

#### Phase 3: T2 Gate Compliance (1 week)
- [ ] Run family_report.py on XM-1 signal families
- [ ] Document gate status for all families
- [ ] Compare against FUT-1 baseline findings
- [ ] Determine if larger universe overcomes T<=10 ceiling

#### Phase 4: Reporting & Handoff (1 week)
- [ ] Create XM-1 ledger JSONs with gate metrics
- [ ] Update FINAL_PROJECT_SUMMARY.md with expansion findings
- [ ] Cleanup/reorganize entry files for new signal types
- [ ] Document structural ceiling findings formally

### 🔍 Key Questions to Answer

1. **Can larger n (442 tickers) overcome the T<=10 ceiling?**
   - With 252 annual bars vs 200 daily, may get 12-13 month-clusters vs 8-10
   - n_eff could potentially reach 50-60 vs 35-50 in FUT-1
   - Still likely below n>=100, but may improve DSR precision

2. **Does PE threshold matter for DSR computation?**
   - FUT-1 used PE < 20 (33rd percentile of 50-bar close distribution)
   - XM-1 can test PE < 15, PE < 25, PE < sector-median
   - May find threshold where config correlation rho improves

3. **Does adding mom/sue improve DSR or just reduce n?**
   - Positive sue filter may increase per-ticker returns but reduce trade count
   - May need to balance n_eff vs DSR quality

4. **Is the DSR=0.423 FUT-1 result replicable on equities?**
   - Config correlation rho=0.0650 may differ with 442 vs 8 configs
   - Need to measure rho over available periods

### 📈 Success Metrics

| Metric | FUT-1 Baseline | XM-1 Target | Improvement |
|--------|---------------|-------------|-------------|
| DSR computable | ✅ 0.423 | ✅ 0.423+ | Maintain or improve |
| n_eff | 5 | 10-20 | 2-4x improvement |
| n>=100 gate | ❌ No | ⚠️ Maybe (50-80) | Partial improvement |
| PSR vs luck ceiling | 0.591 vs 0.992 | 0.600+ vs 0.990+ | Modest improvement |
| T2 gates pass | 0/6 | 1-2/6 | Partial success |
| **Primary goal** | DSR breakthrough | Replicable DSR on larger universe | Validate methodological advance |

### ✅ Immediate Next Steps

1. **Access gx10 panel.csv** and verify 442 ticker `ey` field availability
2. **Implement RSI30 PE signal** on XM-1 universe using panel data fundamentals
3. **Run family_report.py** and document gate metrics
4. **Compare DSR vs FUT-1 baseline** (0.423)
5. **Test parameter variants** (PE thresholds, mom/sue filters)
6. **Document findings** in XM-1 ledger JSON and updated project summary

### 💡 Key Insight

The RSI30 PE DSR=0.423 breakthrough is the project's primary methodological advance. If this replicates on the XM-1 equity universe with 442 tickers (even with T<=10 ceiling limiting n_eff), it validates that **indicator signals enable skill measurement across asset classes**, not just futures. This would be a significant methodological contribution beyond the specific trading signals.

Even if the structural ceiling prevents n>=100 compliance on daily bars, the DSR computation advance applies to any asset class with sufficient config diversity — the 442 tickers provide far more config diversity than the 8 FUT-1 contracts.

**Project expansion is the natural next step.** Access to gx10 panel.csv will determine feasibility and timeline.