# Chile | Economic Pulse

An English-language Streamlit dashboard for monitoring Chile, with a white and Kellogg-purple design, eight latest-value cards, and eight interactive charts arranged in two columns. History starts in **2001**, with shorter coverage explicitly disclosed.

## Indicators and definitions

| Indicator | Displayed unit and frequency | BCCh BDE code | Transformation / coverage |
|---|---|---|---|
| Real GDP growth | % YoY, quarterly | `F032.PIB.FLU.R.CLP.EP18.Z.Z.0.T` | 100 × (GDP / same quarter one year earlier − 1); chained real GDP, reference 2018, original series |
| CPI inflation | % YoY, monthly | `F074.IPC.V12.Z.EP23.C.M` | Published 12-month inflation from January 2011; official historical inflation `F074.IPC.IND.Z.EP09.C.M` before 2011, shown separately |
| Unemployment | %, rolling three-month quarter, monthly release | `F049.DES.TAS.INE9.10.M` | National original ENE rate; labelled by ending month; begins March 2010 |
| Policy rate, TPM | % annual, daily | `F022.TPM.TIN.D001.NO.Z.D` | Nominal regime only, from 9 August 2001; earlier UF-indexed target excluded |
| 10-year government yield | % annual, irregular auction observations | `F022.BTP.TIN.AN10.NO.Z.D` | CLP Treasury BTP auction yield, 365-day basis; starts 2007; markers only; latest auction, not a daily market quote |
| USD/CLP | CLP per USD, daily | `F073.TCO.PRE.Z.D` | Official observed rate; higher = weaker CLP; not inverted or normalized |
| Copper | USD/lb, daily / historical monthly | `F019.PPB.PRE.100.D` | LME Grade A settlement; historical monthly series `F019.PPB.PRE.40.M` through September 2012, daily series from October 2012; distinct segments |
| IMACEC | % YoY, monthly | `F032.IMC.IND.Z.Z.EP18.Z.Z.0.M` | 100 × (original linked index / same month one year earlier − 1); source index 2018 = 100 |

Growth calculations use matching calendar periods, not shifts through incomplete rows. There is no seasonal adjustment, interpolation, forecast, artificial daily repetition, or app-created rebasing. The CSV includes original inputs and year-ago denominators. Zero and negative growth observations are retained.

The Treasury auction yield is deliberately distinguished from a secondary-market government bond benchmark and from UF-indexed yields. Auctions can be far apart; its card always shows the actual auction date.

The BCCh copper search catalogue has an inconsistent legacy description mentioning ounces. The official daily BDE table identifies `F019.PPB.PRE.100.D` as refined LME copper **USD/lb**; the app uses that published unit, without division by 100 or conversion to ounces. See the official daily table below.

## Primary / official sources

Observations are obtained directly from the Banco Central de Chile BDE API. The Bank produces national accounts, policy rates and the observed exchange rate. CPI and unemployment originate with INE and are disseminated through the official BDE; copper is the official BDE dissemination of the LME settlement price. No social-media or unofficial economic aggregator is used.

- [BCCh API documentation](https://si3.bcentral.cl/estadisticas/Principal1/Web_Services/documentacion.html)
- [BCCh API activation](https://si3.bcentral.cl/estadisticas/Principal1/Web_Services/acceso_api.html)
- [BCCh series catalogue](https://si3.bcentral.cl/Search/Buscar/Index/)
- [Official BTP 10-year auction table](https://si3.bcentral.cl/siete/ES/Siete/Cuadro/CAP_EST_OMA/MN_EST_OMA/EM_OMA_BTP10?idSerie=F022.BTP.TIN.AN10.NO.Z.D)
- [Official copper daily table and units](https://si3.bcentral.cl/siete/ES/Siete/Cuadro/CAP_EI/MN_EI11/EI_PROD_BAS_DIARIO?idSerie=F019.PPB.PRE.100.D)
- [Official TPM definition and regime change](https://si3.bcentral.cl/Bdemovil/BDE/Series/MOV_BD_TI1)
- [INE](https://www.ine.gob.cl/)

Each chart also links its exact series code, shows units, frequency, latest observation period, coverage, methodology, and last successful retrieval timestamp. Retrieval dates are not presented as publication dates.

## Deploy without installing Python locally

1. Create a **public** GitHub repository, suggested name `chile-economic-dashboard`, including a README. Upload the contents of this folder at the repository root. `app.py`, `data_pipeline.py` and `requirements.txt` must be at the top level. Also include `.github/workflows/refresh.yml` and `.streamlit/config.toml`. Do not upload the surrounding folder as a subfolder.
2. In the repository, open **Settings → Secrets and variables → Actions → New repository secret**. Name: `BCCH_API_TOKEN`. Value: your activated, private BCCh token. Do not put it in a file, README, commit, screenshot, chat, or variable marked public.
3. Open **Actions → Refresh Chile data → Run workflow → Run workflow**. Allow workflows if GitHub asks. Wait for completion. A successful first run creates `data/latest.json` and `data/observations.csv`. Open the workflow if it fails. A partial run retains last good observations and visibly fails its final check; the dashboard identifies affected indicators.
4. At [Streamlit Community Cloud](https://share.streamlit.io/), create a public app from this GitHub repository, branch `main`, main file `app.py`. Select **Python 3.12** under Advanced settings.
5. In private Streamlit Secrets, enter the repository path (replace owner/name with your actual values):

   ```toml
   GITHUB_REPOSITORY = "Isadora-Maturana/chile-economic-dashboard"
   ```

   This allows an open dashboard to check the current public snapshot automatically every five minutes instead of waiting for code redeployment. No BCCh token is needed in Streamlit for this snapshot-only setup.
6. Deploy. Check eight populated cards, source dates and eight charts. Save the Streamlit URL.

### Optional direct refresh from the app

For direct BCCh downloads when the app opens or **Refresh data** is pressed, also add `BCCH_API_TOKEN = "your-private-token"` to **Streamlit Secrets**, never to the public repository. This is optional; the GitHub schedule works without it. Direct results remain in app memory, and do not update the repository snapshot. Missing/expired credentials produce an explicit status instead of invented numbers.

## Automatic morning refresh

The workflow runs independently of dashboard visitors at a target of **08:00 America/Chicago**, automatically allowing for U.S. daylight saving time. Two separate UTC schedule slots (13:00 and 14:00) are declared; a gate uses the scheduled slot and Chicago's current offset to select the correct one, even if the job starts late. **Run workflow** bypasses the timing gate.

GitHub Actions schedules are best effort, not a guarantee of execution exactly at 08:00. Public-repository schedules may be disabled after inactivity; check Actions if the app reports an overdue refresh. If strict execution at exactly 08:00 is essential, deploy the fetch job on a managed scheduler with a suitable service guarantee.

The cutoff is the previous calendar day in America/Chicago. This excludes observations bearing today's date, but it does **not** reconstruct what had already been published yesterday: the API supplies its current vintage, including revisions. Monthly/quarterly indicators retain the latest released period rather than pretending to have yesterday's observations. Market holidays and infrequent auctions are not missing refreshes. Successful and failed refresh states remain visible, and the last good data are preserved when a series fails.

Keep the BCCh token active and renew it before expiry. Store replacements in the same private secret fields. Configure GitHub Actions write permission if account or organization policy blocks snapshot commits. Only official observations and metadata are committed; credentials are never written to data files.

## Downloads

- CSV: all observations from 2001 within available coverage, displayed value, unit, frequency, original input, year-ago denominator, series code, history/current segment, source URL, last successful retrieval and status.
- JSON: complete dashboard snapshot and per-series status. A failed fetch cannot be mistaken for a new successful download.

The history selector changes charts only; latest-value cards and downloads retain the full available coverage. This is stated in the app.

## Verification and limitations

Automated tests cover calendar-matched YoY growth, missing periods, non-finite and provider-missing values, zero/negative growth, the 2001 boundary, source-segment joins, nominal TPM filtering, token-safe errors, partial refresh preservation, date cutoff and daylight saving. Streamlit rendering is also checked separately during preparation.

Live authenticated retrieval must be checked with the owner's newly activated private token. No live authenticated download is claimed until the first successful workflow or direct refresh. No placeholder market values are bundled.

Independent spot checks after deployment:

1. Download the CSV. For GDP or IMACEC, verify `100 × (raw_value / year_ago_value − 1) = value` for one row.
2. Confirm the USD/CLP card is in **pesos per US dollar**, using its BCCh source date.
3. Check copper against the official USD/lb daily table; confirm no unnecessary factor of 100.
4. Confirm unemployment shows the moving quarter's ending month and the bond card shows an auction date.
5. Run the workflow again and confirm the retrieval time changes while unchanged observations retain their own dates.

The dashboard supports monitoring; these indicators alone do not establish whether a specific project should be financed or an investment made.

## Development

Python 3.12. Install `requirements.txt`; run `streamlit run app.py`. Run `python -m unittest discover -s tests` for the data checks. The scheduled collector itself only needs requests and tzdata.

AI assistance: OpenAI Codex, preparation date 30 November 2026. Preserve the prompts/chat screenshots separately if required for class. The exact model name should be recorded from the model selector visible in the user's session rather than inferred.
