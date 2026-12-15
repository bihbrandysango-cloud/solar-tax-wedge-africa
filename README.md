# The productive-use tax gap

How import duty, VAT and import levies change the price and payback of four solar systems used by small businesses in Cameroon, Nigeria, Ghana, Kenya and Zambia.

**Main finding:** taxes raise the price of a solar fridge by 21 to 41% in all five countries and add 8 to 17 months to its payback. In Cameroon, Kenya and Zambia the fridge is taxed far more than the panels, batteries and pumps around it (Cameroon: 35% against 4% or less).

## Files
- `data/tax_rates.csv`: duty and VAT by country and component, each with source, page and status (official / secondary / assumption) and a low-high range
- `data/other_levies_and_vat.csv`: standard VAT and other import levies
- `data/capstone_solar_financial_impact.csv`: reference prices and annual savings (Women Techsters capstone, 49 countries)
- `model.py`: tax wedge, payback, ablation, policy scenarios and 10,000-run Monte Carlo
- `output/`: results tables and figures
- `paper/`: the working paper (PDF, 1 December 2026); the public version is on SSRN: https://ssrn.com/abstract=7779598
- `sources/README.md`: the customs handbooks and policy studies the rates come from

## Run
```
python model.py
```
Needs Python 3 with pandas, numpy and matplotlib. Results and figures are written to `output/`.

## Status
Preprint posted on SSRN, 15 December 2026: https://ssrn.com/abstract=7779598 (DOI: 10.2139/ssrn.7779598). Under peer review at Energy for Sustainable Development (submitted 11 December 2026). Rates marked secondary or assumption still need checking against official tariff schedules.

## Licence
Code: MIT (see `LICENSE`). Data tables and figures: CC BY 4.0, please cite the working paper.

## Cite
Sango, B. B. (2026). The productive-use tax gap: how import taxes change the price and payback of solar equipment for small businesses in five African countries. SSRN preprint. https://doi.org/10.2139/ssrn.7779598
