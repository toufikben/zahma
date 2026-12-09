# Legitimate EEA-billing and enterprise/reseller paths for a solo Algerian developer (2026)

## Key Question 1: What does Google require as proof of a genuine EEA billing address?

### Takeaway
Factual research only, not legal/tax advice — a lawyer/accountant is needed before forming anything. Google's public docs key EEA status to the **billing account address / payments-profile country**, not to the developer's passport or physical location, and publish **no documentary checklist** (utility bill, lease, incorporation certificate) for self-serve EEA billing in the pages found; the EEA country list is closed and the **UK is not on it**.

### Cited Findings
- EEA terms apply to "all projects linked to billing accounts with an address in the EEA" from 8 July 2025 — [Google Maps Platform EEA FAQ](https://developers.google.com/maps/comms/eea/faq)
- Google's EEA country/territory list is: Åland, Austria, Azores, Belgium, Bulgaria, Canary Islands, Ceuta & Melilla, Croatia, Cyprus, Czechia, Denmark, **Estonia, France**, Finland, French Guiana, Germany, Greece, Guadeloupe, Hungary, Iceland, Ireland, Italy, Jan Mayen, Latvia, Liechtenstein, Lithuania, Luxembourg, Madeira, Malta, Martinique, Mayotte, Netherlands, Norway, Poland, Portugal, Réunion, Romania, Saint-Martin, Slovakia, Slovenia, Spain, Sweden — **United Kingdom / Gibraltar / Switzerland are absent** — [Google Maps Platform EEA FAQ](https://developers.google.com/maps/comms/eea/faq)
- If "Customer's billing account address is in the European Economic Area, these Google Maps Platform EEA Terms of Service will govern" — [Google Maps Platform EEA ToS](https://cloud.google.com/terms/maps-platform/eea)
- EEA Service Specific Terms "apply to Customers who have a billing account address in the European Economic Area" — [Google Maps Platform EEA Service Specific Terms](https://cloud.google.com/terms/maps-platform/eea/maps-service-terms)
- At Cloud Billing creation: "The country you select affects the payment options available", "currency … automatically assigned based on the country you select", "Choose your country (and currency) carefully, as you can't change these selections later", and additional tax information may be required depending on country tax requirements — [Create a new self-serve Cloud Billing account](https://docs.cloud.google.com/billing/docs/how-to/create-billing-account)
- "You can't change a legal country or region associated with your current payments profile … you must create a new payments profile" — [Change your legal or billing address — Google Payments Help](https://support.google.com/payments/answer/6220310)
- Cloud Billing mailing addresses "can include the legally registered business address" — [Manage your billing account](https://cloud.google.com/billing/docs/how-to/manage-billing-account)
- EU tax handling differs by account type: EU Business Accounts — "VAT charges are not added to your account. You're responsible for determining taxes due at your country's local rate"; individual entrepreneur accounts are charged VAT at local rate — [Taxes in your country](https://docs.cloud.google.com/billing/docs/resources/vat-overview)
- EEA ToS §3.3.2 still prohibits, even in EEA: scraping/storing Google Maps Content outside the Services, caching except as expressly permitted in the SST, and creating content based on Google Maps Content — [Google Maps Platform EEA ToS](https://cloud.google.com/terms/maps-platform/eea)
- EEA SST §20 (Routes API): "Customer may not use description or steps from the Routes API With any Map"; caching allowed only for latitude/longitude up to 30 days — [Google Maps Platform EEA Service Specific Terms](https://cloud.google.com/terms/maps-platform/eea/maps-service-terms)
- EEA SST §18 (Roads API): "Customer may not use speed limits from the Roads API With any Map" — [Google Maps Platform EEA Service Specific Terms](https://cloud.google.com/terms/maps-platform/eea/maps-service-terms)
- EEA SST §4: real-time navigation / real-time-driving apps must comply with EEA Safety Requirements; if a non-Google route is used on/alongside a Google map, UI must state "Routing provided by [name of 3P route provider]" — [Google Maps Platform EEA Service Specific Terms](https://cloud.google.com/terms/maps-platform/eea/maps-service-terms); [EEA Safety Requirements](https://cloud.google.com/terms/maps-platform/eea-safety-requirements)

### Inferences
- A genuine EEA billing profile = payments profile created for that EEA country, with the entity's legal name/registered address and correct tax info — Google then treats linked projects as EEA customers regardless of where the human sits. The billing country is effectively locked at creation (new profile/account needed to change).
- Under EEA SST the blanket pre-2025 "No Use with Non-Google Maps" ban is gone; restrictions are now per-service. For Routes, only *description/steps* are barred "With any Map" — duration/distance fields are not named in §20, which is the textual opening for showing a duration number on a third-party map (with attribution and distinguishing Google content per §2). Storage of durations and snapping own network from speed readings are **not** granted by §20/§18 and collide with the general no-store/no-cache/no-create-content rules.

### Gaps
- No Google primary source found publishing a documentary proof checklist for EEA billing addresses (what triggers verification, which documents, whether payment-card issuing country must match billing country). Confirm in writing with Google Maps Platform Support / Sales before relying on any entity.
- Whether a *reseller's* EEA billing subaccount makes an Algerian end-customer's project an "EEA customer" is not answered by public docs found — see Key Question 5.

## Key Question 2: Estonia e-Residency OÜ — remotely openable by a non-resident, EEA billing, costs, tax flags?

### Takeaway
Yes — this is the one purpose-built, legitimately remote EEA option: an Estonian OÜ has an Estonian registered (legal) address, Estonia is on Google's EEA list, and the official e-Residency programme prices year one at roughly €600 DIY / €1,300 with an accountant. The catch is tax: e-Residency confers no tax residence, and managing the OÜ from Algeria probably creates Algerian tax exposure/PE — needs Algerian + Estonian advice.

### Cited Findings
- Official costs: e-Residency application €150 (€165 from 2027), register OÜ €265, contact person €200–400/year, accounting from €50/month, "TOTAL (first year rough costs) Ca €600 (DIY) / Ca €1300 (with accounting support)"; annual report filing is mandatory even for inactive companies — [e-Residency Knowledge Base: Costs & fees](https://learn.e-resident.gov.ee/hc/en-gb/articles/360000625118-Costs-and-fees)
- A contact person in Estonia must be designated when the management board is abroad, because the board usually has no Estonian establishment where documents can be served / entered as legal address — [EMTA: E-services and communication](https://www.emta.ee/en/business-client/registration-business/non-residents-e-residents/e-services-and-communication)
- "An e-resident is not an Estonian resident"; an Estonian company formed by an e-resident *is* an Estonian tax resident company, but "if the business activities … are carried out elsewhere or managed from outside Estonia, the income … will be taxed in the foreign country" and e-Residency "does not automatically exempt from taxation elsewhere" — [EMTA: Tax residency](https://www.emta.ee/en/private-client/foreigner-non-resident/tax-residency)
- "Income of Estonian companies is also taxed abroad when the management of Estonian companies occurs outside of Estonia"; a foreign PE's profit is taxed primarily in the foreign country — [EMTA: Tax liabilities of companies established by e-residents](https://www.emta.ee/en/business-client/registration-business/non-residents-e-residents/tax-liabilities-companies)
- Secondary 2026 cost analyses converge on modestly higher real-world running costs: contact person + legal address €125–400/yr, bookkeeping €50–260/month excl. VAT, lean one-person OÜ about €1,190–2,315 in year one and €725–1,850/yr thereafter — [Nomad Entity: Estonia company formation cost 2026](https://nomadentity.com/en/blog/estonian-ou-cost-2026); contradicted in range (not direction) by [Enty: Estonian e-Residency fees 2026](https://enty.io/blog/estonian-e-residency-fees-2026-every-cost-line-item) (€700–2,000/yr recurring)
- EU B2C digital services sold by an EU-established company are taxed at the consumer's destination-country VAT rate, declarable in one quarterly OSS return in the member state of establishment — [CompanyForBusiness: EU VAT and OSS for Estonian OÜs](https://companyforbusiness.ee/services/vat-services/eu-vat-and-oss)

### Inferences
- Google billing country follows the *entity's* registered address in practice: create the Google payments profile as the OÜ, legal address = its Estonian legal (virtual-office) address, tax info = OÜ's Estonian details. Estonia is expressly EEA-listed by Google, so the project gets EEA ToS/SST.
- Realistic budget: **~€1,300–2,000 year one, ~€800–1,850/yr after** (official €600 DIY is unrealistic for a trading company — the same official page recommends a professional accountant). Excludes Google Maps usage fees, banking fees, and any Algerian filing costs.
- VAT/OSS: selling app subscriptions to EU consumers from an Estonian OÜ generally means destination-rate VAT via Union OSS (or Estonian VAT registration above thresholds / if electing) — an accountant must determine registration duties; note Google's own charges to an EU *business* account are not VAT-added by Google (reverse-charge responsibility sits with the OÜ).

### Gaps
- Whether Estonia will issue the OÜ an EU VAT number without genuine Estonian economic connection, and current VAT registration threshold/rate, were asserted inconsistently by secondary sources and not verified against EMTA primary pages in this pass — verify with EMTA/an accountant.
- Algeria-side treatment (place-of-effective-management, PE, CFC, currency/accounting rules for a resident owning a foreign company) is not covered by any source found — Algerian tax counsel essential; the OÜ does not move personal tax residence.

## Key Question 3: UK Ltd — can a non-resident form it remotely, and does UK billing count as EEA at Google?

### Takeaway
A UK Ltd is genuinely formable remotely by a non-resident and cheap, **but it fails the objective**: post-Brexit UK billing = **non-EEA terms at Google**, because the UK is simply absent from Google's EEA list. Do not buy a UK company to get EEA ToS.

### Cited Findings
- "Directors do not have to live in the UK but companies must have a UK registered office address" — [GOV.UK: Appoint directors](https://www.gov.uk/limited-company-formation/appoint-directors-and-company-secretaries)
- Registered office must be "appropriate" (mail can be delivered, accessible during office hours); PO Box-only addresses are barred; provider addresses must meet the same tests, on pain of strike-off — [GOV.UK: Registered office address rules](https://www.gov.uk/limited-company-formation/company-address)
- From 1 February 2026: online incorporation £100, confirmation statement £50/yr — [Companies House fees (GOV.UK)](https://www.gov.uk/government/publications/companies-house-fees/companies-house-fees)
- Google's EEA list (Key Question 1) contains no United Kingdom entry, and EEA ToS/SST apply only where the billing account address is in the EEA — [Google Maps Platform EEA FAQ](https://developers.google.com/maps/comms/eea/faq); [EEA Service Specific Terms](https://cloud.google.com/terms/maps-platform/eea/maps-service-terms)
- Secondary agent pricing for non-residents: registered office typically £99–199/yr, annual accounts/tax return from ~£199/yr, confirmation statement £50/yr, Companies House fee £100 from Feb 2026 — [HynoGo: UK Ltd formation for non-residents 2026](https://hynogo.com/blog/uk-ltd-formation-non-residents-complete-guide-2026); [Dorsko: Real cost of a UK Ltd for non-residents 2026](https://dorskoformations.com/uk/blog/uk-ltd-non-resident-real-cost-hidden-fees-2026)

### Inferences
- Realistic lean cost: **~£400–600/yr** (formation £100 once + £50 confirmation + £99–199 registered office + from-£199 accounts), before agent bundles (£119–1,500 one-off observed) and bank fees. Cheaper than Estonia, but buys non-EEA Google terms — i.e., the blanket "No Use with Non-Google Maps" regime the EEA path is meant to escape.
- The billing-country-follows-entity logic would make UK Ltd → UK payments profile → non-EEA Google customer. Geographic Europe ≠ Google EEA list.

### Gaps
- Current Companies House identity-verification duties for overseas directors/PSCs (secondary sources say mandatory via GOV.UK One Login or an ACSP from autumn 2026) not verified against a primary Companies House page in this pass.
- UK corporation tax/VAT filing costs and any HMRC "central management and control abroad" risks not researched — accountant needed if pursued for other reasons.

## Key Question 4: France micro-entrepreneur/auto-entrepreneur (and other EEA states) — residence required?

### Takeaway
Closed to an Algerian resident in Algeria as an *entrepreneur individuel*: French official guidance says exercising activity as a sole trader "implies residing in France" with a permit allowing non-salaried activity. A French *société* can be directed from abroad in principle, but that route was not substantiated as a practical remote solo path. No remotely-openable Ireland/Germany sole-trader path was verified from primary sources.

### Cited Findings
- Service-Public Entreprendre (third-country nationals): "Un étranger peut créer une entreprise en France sans y résider" (company creation without residing is possible), **but** "l'exercice d'une activité en tant qu'entrepreneur individuel implique de résider en France et de disposer d'un titre de séjour autorisant l'exercice d'une activité non salariée" — [Service-Public Entreprendre: Un étranger peut-il créer une entreprise en France ?](https://entreprendre.service-public.gouv.fr/vosdroits/F22494)
- The same official page allows directing a French company (*mandataire social*) without residing in France, while habitual effective activity in France requires an appropriate residence permit — [Service-Public Entreprendre](https://entreprendre.service-public.gouv.fr/vosdroits/F22494)
- EU/EEA/Swiss citizens need no residence/work permit to register as auto-entrepreneur and may register from another EU country with a business address — [Microchrono: Auto-entrepreneur for EU/EEA/Swiss citizens](https://microchrono.fr/en/auto-entrepreneur-for-eu-citizens) (secondary; inapplicable to an Algerian national)
- Secondary guidance states a non-European must live in France and hold a permit allowing self-employed activity, while EU nationals may register without living in France — [BravoLisa: Foreign auto-entrepreneur in France](https://bravolisa.com/fr/en/knowledge/foreign-auto-entrepreneur-france)

### Inferences
- France micro-entrepreneur is **not** a fake-address-free remote option for a solo developer living in Algeria. The only French door left ajar is forming a société (e.g., SASU/SARL) directed remotely — but bank account, substance, French accounting/tax filings and "effective exercise" boundaries make it unverified and almost certainly not cheaper than Estonia.
- For Ireland/Germany/Netherlands sole traders, residence/address/bank requirements are the norm; no primary source in this pass documented a fully remote, non-resident, no-substance registration. Treat claims from formation-agent marketing as unverified.

### Gaps
- No primary-source costs or remote-formation procedure verified for a French société owned/directed by a non-resident Algerian, nor for Irish/German/Nordic sole-trader or BV/Ltd formations without EU residence.
- Note: registering for EU VAT OSS (Non-Union scheme) from Algeria is a *sales-tax* registration only — sources found do not treat it as creating an EEA billing address/entity for Google purposes; do not conflate the two.

## Key Question 5: Google Maps Platform resellers/distributors — active in 2026? Can a reseller grant broader rights than standard EEA SST?

### Takeaway
Resellers/partners are active in 2026 and can change *who invoices you and how* — but under Google's own conflict-of-terms rule a reseller **cannot** grant rights beyond the EEA SST via its order form. The open question with real upside is whether an EEA reseller's billing subaccount makes your project an EEA customer — public docs don't settle it; get it in writing.

### Cited Findings
- EEA ToS §17.1: if you order from a reseller, fees are set between you and the reseller and paid to the reseller; Google gives no SLA credits to reseller customers — [Google Maps Platform EEA ToS](https://cloud.google.com/terms/maps-platform/eea)
- EEA ToS §17.2 conflict order: "the Agreement, the terms at any URL (including the URL Terms), and the Reseller Order Form" — expressly, "if there is a conflict between the Maps Service Specific Terms and the Reseller Order Form, the Maps Service Specific Terms will control" — [Google Maps Platform EEA ToS](https://cloud.google.com/terms/maps-platform/eea)
- EEA ToS introduction: terms apply to customers of "an unaffiliated Google Maps reseller … (subject to the 'Reseller Orders' section)" — [Google Maps Platform EEA ToS](https://cloud.google.com/terms/maps-platform/eea)
- EEA SST preamble: "if the order is placed by a Reseller, then the term 'Customer' … means Customer and/or Reseller based on which entity is accessing the applicable Service" and EEA SST apply to customers "who have a billing account address in the European Economic Area" — [EEA Service Specific Terms](https://cloud.google.com/terms/maps-platform/eea/maps-service-terms)
- Google Cloud reseller model: resellers get Google Cloud Billing accounts "provided by Google … This account pays for Google Cloud and Google Maps usage"; for a customer they create subaccounts (billing subaccount per customer) — [Set up your Google Cloud reseller account](https://knowledge.workspace.google.com/reseller/cloud/console/set-up-your-google-cloud-reseller-account)
- Live partner directory (2026) lists Google Maps Platform partners with Sell/Service designations, e.g., SADA (Premier Partner, GCP – Sell, "Google Maps Platform Mobility Initiative"), HCLTech (products incl. Google Maps Platform), Searce, DoiT, Onix (all with Google Maps Platform expertise/Mobility Initiative) — [Google Cloud Partner Directory: Google Maps Platform](https://cloud.google.com/find-a-partner?products=Google+Maps+Platform)
- Named regional claims (self-published, verify in directory): iSolution (MENA brand "iSMENA") announces itself "Google Maps Platform Authorized Partners and Resellers" — [iSolution news](https://www.ismena.com/news/google-maps-partner); Globema (Poland/EU) describes itself as a global distributor offering flexible monthly/quarterly/annual payment through partner licensing — [Globema: New Google Maps Platform licensing methods](https://google.globema.com/2025/01/13/new-google-maps-platform-licensing-methods)

### Inferences
- Resellers sell billing convenience, invoicing/currency, support and sometimes volume discounts — not expanded usage rights. Any reseller promising "display on third-party maps / storage" beyond the SST is contradicting §17.2; the SST wins.
- The legitimate reseller upside is jurisdictional: if an EEA-established reseller provisions your project under its EEA billing account/subaccount, Google might treat the project as EEA-billed. That mechanism is plausible from the SST preamble but **unconfirmed** — it is the single most valuable written question to put to a candidate reseller (and it needs no entity formation by you).

### Gaps
- No public Google source found stating whether EEA status follows the reseller's billing address or the end customer's address in reseller-subaccount arrangements, nor a Google-published list specifically titled "Maps Platform resellers" (directory mixes Sell/Service partners).
- Reseller margins/minimums and MENA availability/#named authorised resellers in Algeria's region not documented by Google primary pages found; iSolution/Globema claims above are vendor self-descriptions.

## Key Question 6: Enterprise / Premium negotiated licensing — can Google Sales contractually grant (a) duration display on non-Google maps, (b) snapping speedReadingIntervals to own network, (c) storage of derived durations? Minimums?

### Takeaway
The old Premium Plan is dead; today's "Enterprise" is a custom, contact-sales subscription with **no published minimums or prices**. Contractually, only a Google-signed written amendment could grant (a)/(b)/(c) beyond the SST — and no published precedent was found that Google grants them. Note (a) may already be largely permitted under EEA SST for durations (see Key Question 1), so (b) and (c) are the real asks.

### Cited Findings
- "The Google Maps Platform Premium Plan is no longer available for sign up or new customers" — [Premium Plan FAQ](https://developers.google.com/maps/premium/faq)
- Premium/Standard were replaced by Google Maps Platform effective June 2018, existing Premium customers migrating at contract end — [Ubilabs: Google Maps turns into a platform](https://ubilabs.com/en/insights/information-about-google-maps-platform)
- Current official pricing: Starter $100/mo (50k calls), Essentials $275/mo (100k), Pro $1,200/mo (250k); Enterprise = "Custom monthly calls … Contact sales" with custom discounts — [Google Maps Platform Pricing](https://mapsplatform.google.com/pricing/)
- Mobility packages (Activate/Optimize/Accelerate) are sold at a fixed price per mobility transaction via sales contact — [Mobility services policy overview](https://developers.google.com/maps/documentation/mobility/services/terms)
- For customers with a negotiated agreement: from 8 July 2025 the EEA SST "will be incorporated into your negotiated agreement with Google" upon material modification — [Google Maps Platform EEA FAQ](https://developers.google.com/maps/comms/eea/faq)
- EEA ToS §16.12: "any amendment to the Agreement must be in writing, expressly state that it is amending this Agreement, and be signed by both parties" — [Google Maps Platform EEA ToS](https://cloud.google.com/terms/maps-platform/eea)
- EEA ToS §9.4 termination-for-convenience is "Subject to any financial commitments in an Order Form or addendum" — i.e., negotiated commitments live in order forms/addenda — [Google Maps Platform EEA ToS](https://cloud.google.com/terms/maps-platform/eea)
- EEA SST §18 bars using Roads API speed limits "With any Map"; §20 bars Routes description/steps "With any Map" and allows caching lat/lng only; EEA ToS §3.3.2 bars storing Google Maps Content and creating content from it — [EEA Service Specific Terms](https://cloud.google.com/terms/maps-platform/eea/maps-service-terms); [EEA ToS](https://cloud.google.com/terms/maps-platform/eea)

### Inferences
- (a) *Durations on a third-party map*: under EEA SST §20 the named prohibitions are description/steps only, so a bare duration readout is arguably already permitted for EEA-billed customers (subject to attribution, distinguishing Google content, safety requirements if driving-related). A negotiated clause would be belt-and-braces confirmation, not a new right.
- (b) *Snapping speedReadingIntervals to your own network* and (c) *storing derived durations*: these run into "create content based on Google Maps Content" / no-store / caching-only-lat-lng. Only an express signed addendum from Google could grant them; a reseller order form cannot (§17.2, Key Question 5).
- Pricing expectation-setting: published self-serve ceilings are $100/$275/$1,200 per month; Enterprise is quote-only. Historically Premium was an annual prepaid credits licence — today's equivalent (annual commitment + custom calls) implies a sales conversation measured in committed spend, but **no minimum figure is published**, so any number would be speculation.

### Gaps
- No reliable source found publishing (i) Enterprise minimum annual commitments, (ii) named large-customer precedents granting third-party-map display, own-network snapping, or derived-data storage rights, or (iii) Google Sales' current appetite for such clauses. These are only establishable via a Contact Sales / account-team conversation with a concrete term sheet (volumes, fields, retention).

## Key Question 7: Google Maps Platform for Automotive / Fleet Engine — licensing scope; does it permit departure-advisor use in a consumer app?

### Takeaway
No evidence found that Automotive or Fleet Engine licensing opens a consumer departure-advisor on your own third-party map. Fleet Engine is a sales-led Mobility package for operating tracked vehicles/journeys; Automotive/embedded use is a vehicle-system context. Both sit outside the self-serve EEA-billing question.

### Cited Findings
- Mobility services are three sales-led packages (Activate, Optimize, Accelerate) at "a fixed cost per mobility transaction", and Fleet Engine access is a Mobility-package feature: "get access to industry-specific services that are available only through the Mobility packages, such as Fleet Engine" — [Mobility services policy overview](https://developers.google.com/maps/documentation/mobility/services/terms)
- Fleet Engine Essentials is built for fleet operators/drivers/consumers around trips and tasks: enable consumer journey tracking (ride request/track in same app), real-time package updates via Consumer SDK, vehicle-operator dispatch views, and a Driver SDK whose driving app sends location updates so Fleet Engine can provide ETA/traffic — [What is the Fleet Engine service?](https://developers.google.com/maps/documentation/mobility/fleet-engine/essentials)
- The Consumer SDK purpose is showing *tracked vehicles'* locations/progress on a web map for the customer of that trip/delivery — [Set up the JavaScript Consumer SDK](https://developers.google.com/maps/documentation/mobility/journey-sharing/on-demand/javascript/setup)
- Under EEA terms, customers "may now use Google Maps Platform Services, where suitable, in embedded vehicle systems" and for real-time navigation with a third-party map only if EEA Safety Requirements are met; embedded use is at the customer's own discretion/responsibility — [Google Maps Platform EEA FAQ](https://developers.google.com/maps/comms/eea/faq); [EEA Safety Requirements](https://cloud.google.com/terms/maps-platform/eea-safety-requirements)

### Inferences
- Fleet Engine's licensed pattern is: you operate vehicles/journeys, Google tracks them, consumers watch *their* trip. Using its routing/ETA machinery as a general "tell every consumer when to leave" oracle on your own map is a different purpose than the documented one and would need the Mobility SST/order form to say so expressly.
- "Embedded vehicle systems" permission in EEA terms concerns in-vehicle systems, not a phone/web departure advisor; the safety-requirements regime (mismatched-road risk) is aimed at real-time driving experiences.

### Gaps
- No primary Google Automotive licensing page was retrieved in this pass stating eligible licensees (OEMs? tier-1s?) or consumer-app exclusions; the Mobility SST full text and per-transaction prices were not published in the pages fetched (sales-gated). Confirm scope/pricing with Mobility sales before treating either programme as a route.

## Synthesis note (within Key Question 2 scope): options actually open without faking an address

### Takeaway
Genuine remote options ranked: (1) Estonia OÜ → real EEA billing; (2) EEA reseller subaccount → *maybe* EEA billing, unconfirmed; (3) direct negotiated Enterprise → EEA or not, rights only if Google signs them. UK Ltd and France micro-entrepreneur do **not** deliver EEA billing/registration for an Algeria-based solo developer.

### Cited Findings
- Estonia first-year official rough cost ca €600 DIY / ca €1,300 with accounting, €265 OÜ registration, €200–400/yr contact person — [e-Residency Knowledge Base](https://learn.e-resident.gov.ee/hc/en-gb/articles/360000625118-Costs-and-fees)
- UK directors need not live in UK but a UK registered office is mandatory, Companies House online incorporation £100 and confirmation £50 (2026) — [GOV.UK: Appoint directors](https://www.gov.uk/limited-company-formation/appoint-directors-and-company-secretaries); [Companies House fees](https://www.gov.uk/government/publications/companies-house-fees/companies-house-fees) — while Google's EEA list omits the UK — [EEA FAQ](https://developers.google.com/maps/comms/eea/faq)
- France sole-trader activity "implies residing in France" plus a permit allowing non-salaried activity — [Service-Public Entreprendre](https://entreprendre.service-public.gouv.fr/vosdroits/F22494)
- Reseller order forms cannot override the SST (§17.2) — [EEA ToS](https://cloud.google.com/terms/maps-platform/eea); Enterprise is custom/contact-sales and Premium is closed to new customers — [Pricing](https://mapsplatform.google.com/pricing/); [Premium Plan FAQ](https://developers.google.com/maps/premium/faq)

### Inferences
- **Estonia OÜ**: ~€1,300–2,000 year 1, ~€800–1,850/yr after (accountant-included), gives genuine EEA billing; principal risk is Algerian tax treatment of a company managed from Algeria (PE/effective-management) — take advice in both countries before trading.
- **EEA reseller**: €0 formation cost; ask the reseller *in writing* whether projects billed under its EEA subaccount are EEA customers under Google's EEA ToS, and confirm Maps Platform Sell authorisation in Google's partner directory. Do not pay for promised usage-rights expansions — legally impossible via order form.
- **Negotiated Enterprise**: ask Google Sales for a signed addendum expressly covering duration display on third-party maps (likely already arguable under EEA SST §20), own-network snapping from speed readings, and derived-duration storage — expect custom committed pricing (unpublished) and no precedent to cite.
- **Not EEA routes**: UK Ltd (£100 + ~£150–350/yr lean) = non-EEA at Google; France micro-entrepreneur = residence-required; OSS VAT registration alone ≠ EEA billing entity.

### Gaps
- Written Google confirmation still needed on: self-serve EEA billing documentary checks; reseller-subaccount EEA status; and Enterprise minimums/scope for items (a)–(c). Algerian tax/currency treatment of a foreign-owned OÜ managed from Algeria not researched — specialist advice required. This note is factual research, not legal or tax advice.
