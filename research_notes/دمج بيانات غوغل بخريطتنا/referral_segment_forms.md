# Alternative Legitimate Forms for Google Maps Traffic Informing a Third-Party Product (2026)

Scope note: technical capability and permission are reported in separate columns throughout. A feature being technically possible is never treated below as evidence that it is permitted. Direct Google documentation/terms are preferred; Issue Tracker statements by Google employees are used only for the undocumented-`ttype` point, where Google has spoken explicitly.

## 1. Google Maps URLs API (`maps/dir/?api=1`) Deep Links — Form 1

### Takeaway
Documented, keyless, expressly permitted linking — but the documented schema has **no `departure_time`/`arrival_time` parameter at all** (feature request still open in 2026), and by design **nothing can be read back**: constructing/opening a link "doesn't call a Google API or return response data." The user gets current-condition directions on Google's own surface and must set any future departure manually there.

### Cited Findings
- Technical form: `https://www.google.com/maps/dir/?api=1&parameters` launches Google Maps (app if installed, else browser) on Android/iOS/desktop with one cross-platform syntax — [Get Started | Maps URLs](https://developers.google.com/maps/documentation/urls/get-started)
- Documented Directions parameters are exactly: `origin`, `origin_place_id`, `destination`, `destination_place_id`, `travelmode` (driving/walking/bicycling/two-wheeler/transit), `dir_action=navigate`, `waypoints` (pipe-separated; up to 3 on mobile browsers, 9 otherwise), `waypoint_place_ids`, `avoid` (ferries/highways/tolls). No departure/arrival-time parameter appears in the list — [Get Started | Maps URLs](https://developers.google.com/maps/documentation/urls/get-started)
- `api=1` is required; without it all parameters are ignored. URLs are limited to 2,048 characters — [Get Started | Maps URLs](https://developers.google.com/maps/documentation/urls/get-started)
- Google employee (Issue 255793865, 19 Sep 2025): "The `ttype` parameter was never supported in the Maps URLs schema… The Maps URLs schema does not support specifying departure or arrival time, it only supports showing transit strips for now," and warns that app-generated `maps.google.com` URLs are "subject to change without notice" — [Issue Tracker 255793865](https://issuetracker.google.com/issues/255793865)
- Feature request 160453518 ("Specify a departure/arrival time for TRANSIT directions?") was still **In Progress** in Oct 2026, with a comment from an events-system developer wanting hand-off for an event date/time — [Issue Tracker 160453518](https://issuetracker.google.com/issues/160453518)
- Governing terms for Maps URLs are the Google Terms of Service + Google Maps Additional (consumer) Terms — **not** the Maps Platform Terms. "You don't need permission to link to Google Maps with text or a button (for example, 'View on Google Maps' or 'Open with Google Maps'). Follow the attribution guidelines if you display Google Maps content directly, and follow the trademark guidelines if you use Google icons, logos, or brand elements" — [Get Started | Maps URLs — Terms and policies](https://developers.google.com/maps/documentation/urls/get-started)
- No API key, Cloud project, or billing required; opening a link incurs no Platform charges — [Get Started | Maps URLs](https://developers.google.com/maps/documentation/urls/get-started)
- Consumer Maps Additional Terms §2 (licence condition) prohibits: redistributing/selling or creating a new product based on Google Maps; copying content except as permitted by the Geo Permissions page/fair use; mass downloading/bulk feeds; creating/augmenting a mapping dataset for a substitute service; using Google Maps with other people's products for real-time navigation except via a specific Google-provided feature (e.g. Android Auto) — [Google Maps Additional Terms](https://www.google.com/help/terms_maps/)
- Caching caveat: if URLs are built from data retrieved via Platform APIs (coordinates/addresses), storing those URLs is subject to Platform Terms caching limits; Place IDs and Street View pano IDs may be stored indefinitely — [Get Started | Maps URLs](https://developers.google.com/maps/documentation/urls/get-started)

### Inferences
- Mere deep-linking is affirmatively invited by the Maps URLs terms (the specific regime for this technical form), so a third-party app linking out does not need the consumer §2 analysis to bless it — but §2 still bars the developer from treating the opened Google Maps session as a data source (copying/scraping results back, building a substitute dataset). Linking ≠ reading back; the terms provide no read-back channel and the technology provides none either.
- Value for "show me traffic at my departure time" is therefore **partial at best**: origin/destination/waypoints/mode can be pre-filled, but the traffic shown is for "now" (or whatever the user then adjusts manually inside Google's UI, which is outside any documented contract with the linker). The premise in the assignment template — pre-filling a future departure via `maps/dir/` — is **not supported** as of the Dec 2026 docs.

### Gaps
- Whether consumer Google Maps UI reliably offers manual "Depart at / Arrive by" adjustment after a `api=1` hand-off on all clients (app vs mobile web) is not documented in the Maps URLs contract; only the employee statement that the schema "only supports showing transit strips for now" is on record — [Issue Tracker 255793865](https://issuetracker.google.com/issues/255793865)

## 2. Android Intents / iOS URL Scheme & Universal Links — Form 2

### Takeaway
Platform-native variants of the same hand-off exist, but **neither documents any departure-time support**, and Android's navigation intent is actively wrong for future-departure preview because it starts turn-by-turn navigation immediately from current location. Same no-read-back property as Form 1.

### Cited Findings
- Android: `ACTION_VIEW` + package `com.google.android.apps.maps`. Four actions: display map (`geo:`), search (`geo:…?q=`), directions/navigation (`google.navigation:q=`), Street View — [Google Maps Intents for Android](https://developer.android.com/guide/components/google-maps-intents)
- Android `google.navigation` parameters are only `q` (endpoint), `mode` (`d` driving default, `b`, `l` two-wheeler, `w`), `avoid` (`t`/`h`/`f`). "Directions are always given from the user's current location" — no origin, no departure time — [Google Maps Intents for Android](https://developer.android.com/guide/components/google-maps-intents)
- Android docs themselves recommend cross-platform Maps URLs generally, reserving Intents for mobile-only features such as turn-by-turn navigation — [Google Maps Intents for Android](https://developer.android.com/guide/components/google-maps-intents)
- iOS: `comgooglemaps://` scheme (no API key needed); directions parameters are only `saddr`, `daddr`, `directionsmode` (driving/transit/bicycling/walking) — [Google Maps URL Scheme for iOS](https://developers.google.com/maps/documentation/urls/ios-urlscheme)
- iOS Universal Links (iOS 9+): a `google.com/maps/...` URL opens the Google Maps app if installed, browser otherwise — [Google Maps URL Scheme for iOS](https://developers.google.com/maps/documentation/urls/ios-urlscheme)
- iOS docs likewise recommend Maps URLs except for mobile-only features like turn-by-turn — [Google Maps URL Scheme for iOS](https://developers.google.com/maps/documentation/urls/ios-urlscheme)

### Inferences
- For a "preview traffic, then decide" UX, the cross-platform Maps URL (Form 1) dominates both platform schemes: the Android navigation intent skips preview entirely, and neither scheme can express origin≠current-location on Android or a future time anywhere.
- Fragility is higher for the iOS custom scheme than for Universal Links/Maps URLs (scheme-availability checks, `canOpenURL` allow-listing needed since iOS 9) — [Google Maps URL Scheme for iOS](https://developers.google.com/maps/documentation/urls/ios-urlscheme)

### Gaps
- No documented result/callback channel from either the Android Maps app or iOS Maps app back to the calling app was found in either platform doc; the "no read-back" conclusion rests on the Maps URLs terms statement plus absence of any documented return mechanism — [Get Started | Maps URLs](https://developers.google.com/maps/documentation/urls/get-started); [Google Maps Intents for Android](https://developer.android.com/guide/components/google-maps-intents)

## 3. "Open in Google Maps" Buttons as Industry Pattern — Form 3

### Takeaway
This is a mature, widespread industry pattern (MLS/listing, parcel, directory apps), and Google's own link guidelines expressly bless text/button linking without permission. The pattern works precisely because the third party gives up the session: all traffic intelligence happens inside Google's surface.

### Cited Findings
- Flexmls: "Driving Directions" turns selected listings into a multi-stop route **in Google Maps** (open it there or copy the link); mobile app taps "open the address right in your phone's map app" — [Berkshire Realtors — Flexmls Driving Directions](https://berkshirerealtors.net/heading-out-to-view-listings-share-driving-directions-easily)
- Paragon (MiRealSource): dialog "will redirect the user to Google Maps via a new browser tab"; reordering etc. only possible after redirect; "When Google updates their map features, customers will enjoy those updates immediately" — [MiRealSource — Driving Directions with GoogleMaps](https://www.mirealsource.com/blog/driving-directions-with-googlemaps)
- RPR app: builds route from saved properties/buyer tour, then user chooses Google Maps / Apple Maps / Waze — [RPR — Driving Directions](https://blog.narrpr.com/support/rpr-app-driving-directions/)
- Land id: "The Land id app itself does not generate directions: rather the app passes the destination location… to your preferred GPS app (Apple/Google Maps, Waze, etc.)" — [Land id — Driving directions](https://support.id.land/driving-directions)
- GeoDirectory (business listings plugin): ships a "[gd_post_directions] Get Directions button" / "Directions on Google Maps" badge per listing — [GeoDirectory — Get Directions button](https://wpgeodirectory.com/documentation/article/how-tos/get-directions-button-google-maps)
- Permission/attribution baseline: no permission needed to link with text/button; attribution guidelines apply only if Google Maps content is displayed directly; trademark guidelines if Google icons/logos/brand elements are used — [Get Started | Maps URLs](https://developers.google.com/maps/documentation/urls/get-started)
- Events-system desire for time-specific hand-off (and its absence) is on the public feature-request record — [Issue Tracker 160453518](https://issuetracker.google.com/issues/160453518)

### Inferences
- Industry practice corroborates the terms reading: listing apps hand off because hand-off is the sanctioned, keyless path; none of the examples attempts to import traffic/ETA back into its own map.
- Attribution burden for a pure button is light (plain-text label safest); using Google's pin/logo assets triggers trademark guidelines — [Get Started | Maps URLs](https://developers.google.com/maps/documentation/urls/get-started)

### Gaps
- No example was found of a mainstream app that pre-fills a *future departure time* in a Google hand-off (consistent with §1), nor of any app legally reading results back from the consumer session.

## 4. Maps Embed API (iframe) — Form 4

### Takeaway
Embed is a display-only iframe on Google's surface inside your page: **no `departure_time` parameter exists in any mode's documented parameter table, no traffic-layer parameter is documented, and no structured data returns** (cross-origin iframe addressed solely by URL parameters; an API key *is* required here, unlike Forms 1–3).

### Cited Findings
- Form: `google.com/maps/embed/v1/MAP_MODE?key=YOUR_API_KEY&PARAMETERS` set as an iframe `src`; five modes: place, view, directions, streetview, search; minimum 200×200px — [Embed a map | Maps Embed API](https://developers.google.com/maps/documentation/embed/embedding-map)
- Directions-mode parameters are exactly: `origin` (required), `destination` (required), `waypoints` (≤20), `mode`, `avoid`, `units`, `center`, `zoom`, `maptype` (roadmap/satellite), `language`, `region`. No departure-time and no traffic parameter — [Embed a map | Maps Embed API](https://developers.google.com/maps/documentation/embed/embedding-map)
- Place/view modes likewise offer only `maptype=roadmap|satellite` etc.; no traffic parameter documented — [Embed a map | Maps Embed API](https://developers.google.com/maps/documentation/embed/embedding-map)
- Quick reference: "Don't use Embed API when you need to customize a web map with your own content and imagery" or "extend an embedded map with programmatic features beyond the iframe URL parameters. Use Maps JavaScript API instead" — [Maps Embed API quick reference](https://developers.google.com/maps/documentation/embed/quick-reference)
- Embed requests are free/unmetered once keyed, but every request must carry the API key — [Embed a map | Maps Embed API](https://developers.google.com/maps/documentation/embed/embedding-map)

### Inferences
- Embed can *show* a Google directions view (with whatever traffic the consumer UI presents by default) next to — but not merged with — a third-party product. It cannot feed a departure-time prediction into our own estimate, cannot color our segments, and cannot return durations. It is a referral surface, not a data channel.
- Note the contrast for §5/§6: the sanctioned way to get programmatic traffic-on-polyline is the Routes API on a **Google** map surface, not Embed.

### Gaps
- Whether the directions-mode iframe's internal UI lets the *end user* toggle a traffic layer or set a departure time is undocumented behaviour inside Google's iframe; no parameter contract exists to rely on.

## 5. Per-Segment Ephemeral Querying Model (Routes API per OSM segment) — Form 5

Model under analysis: own OSM graph as candidate route; for each segment, one Routes API trip query (segment endpoints as origin/destination, `departureTime` set), sum durations / read `speedReadingIntervals`, color **our** segments and draw **our** green alternative.

### Takeaway
Technically constructible but semantically off-label (Google routes between snapped points, not along our edge; traffic-on-polyline is not available at step level), expensive (one higher-rate traffic-aware call per segment), and textually it collides with at least three non-EEA clauses at once — No Creating Content (§3.2.3(c)), No Use With Non-Google Maps (§3.2.3(e) + Service Specific §20.2), and caching/scraping if results are retained (§3.2.3(a)–(b)). Nothing in the texts distinguishes trip-level from segment-level queries; the granularity the API itself defines is waypoint-leg, not OSM-edge.

### Cited Findings — technical
- Routes structure: Route = entire trip origin→destination; Leg = path from one waypoint to the next; Step = discrete manoeuvre within a leg. A single-leg route's leg polyline equals the route polyline — [Review the route response](https://developers.google.com/maps/documentation/routes/understand-route-response); [Request route polylines](https://developers.google.com/maps/documentation/routes/traffic_on_polylines)
- Traffic-aware polyline requires `extraComputations=[TRAFFIC_ON_POLYLINE]`, `travelMode DRIVE|TWO_WHEELER`, routing preference `TRAFFIC_AWARE|TRAFFIC_AWARE_OPTIMAL`, and field masks `routes.travelAdvisory.speedReadingIntervals` and/or `routes.legs.travelAdvisory.speedReadingIntervals`; categories are only `NORMAL|SLOW|TRAFFIC_JAM` over the *returned* polyline's point indexes — [Request route polylines](https://developers.google.com/maps/documentation/routes/traffic_on_polylines)
- "Traffic information is not available in the polyline at the step level" and the step-level `speedReadingIntervals` field is "not currently populated" — [Request route polylines](https://developers.google.com/maps/documentation/routes/traffic_on_polylines); [computeRoutes reference](https://developers.google.com/maps/documentation/routes/reference/rest/v2/TopLevel/computeRoutes)
- Sanctioned rendering pattern in Google's own example: decode the **returned** polyline and color it (blue/orange/red) using Google Maps SDKs — i.e. traffic intervals index Google's polyline points, not a third-party graph's edges — [Request route polylines](https://developers.google.com/maps/documentation/routes/traffic_on_polylines)
- Duration semantics: with `TRAFFIC_AWARE*`, `duration` = ETA with (real-time/predicted) traffic, `staticDuration` = historical-only ETA; with `TRAFFIC_UNAWARE` they are identical; `departureTime` (future) only for traffic-aware requests, defaults to now — [Set the level of traffic data](https://developers.google.com/maps/documentation/routes/config_trade_offs)
- TrafficModel (`BEST_GUESS|OPTIMISTIC|PESSIMISTIC`) applies to `duration`, requires `TRAFFIC_AWARE_OPTIMAL` + `DRIVE`, and BEST_GUESS blends live traffic increasingly near departure — [Specify the traffic model](https://developers.google.com/maps/documentation/routes/traffic-model)
- Waypoint snapping: lat/lng waypoints "can result in the location being snapped to the road nearest to those coordinates — which might not be an access point… or even a road that quickly or safely leads to the destination"; Place IDs preferred for this reason — [Specify locations for a route](https://developers.google.com/maps/documentation/routes/specify_location)
- Cost/latency: `TRAFFIC_AWARE*` billed higher than `TRAFFIC_UNAWARE`; traffic-aware polylines billed at Routes Preferred rate — [Set the level of traffic data](https://developers.google.com/maps/documentation/routes/config_trade_offs); [Request route polylines](https://developers.google.com/maps/documentation/routes/traffic_on_polylines)

### Cited Findings — terms (non-EEA billing; see §7 for EEA)
- "Google Maps Content" expressly includes "traffic data" — [Maps Platform Terms §20](https://cloud.google.com/maps-platform/terms)
- §3.2.3(c) No Creating Content: "Customer will not create content based on Google Maps Content. For example… (iv) use latitude/longitude values from the Places API as an input for point-in-polygon analysis; (vi) convert text-based driving times into synthesized speech results; (vii) use Google Maps Content to improve machine learning and artificial intelligence models, including to train, test, validate or fine-tune the models" — [Maps Platform Terms §3.2.3](https://cloud.google.com/maps-platform/terms)
- §3.2.3(e) No Use With Non-Google Maps: "Customer will not use the Google Maps Core Services with or near a non-Google Map… (iii) link a Google Map to non-Google Maps Content or a non-Google Map" — [Maps Platform Terms §3.2.3](https://cloud.google.com/maps-platform/terms)
- Service Specific §20 (Routes API): §20.1 "may use… without a corresponding Google Map"; §20.2 "Customer must not use Google Maps Content from the Routes API in conjunction with a non-Google map"; §20.3 caching permission extends only to latitude/longitude values (30 days) — [Service Specific Terms §20](https://cloud.google.com/maps-platform/terms/maps-service-terms)
- §3.2.3(a) No Scraping bans "pre-fetch, index, store, reshare, or rehost" and bulk-downloading "directions, distance matrix results…"; §3.2.3(b) bans caching except as expressly permitted — [Maps Platform Terms §3.2.3](https://cloud.google.com/maps-platform/terms)
- §3.2.3(d) No Re-Creating Google Products: no substitute for Google Maps/its features; product must have substantial independent value — [Maps Platform Terms §3.2.3](https://cloud.google.com/maps-platform/terms)

### Inferences (clause-by-clause collision analysis)
- **Create content (§3.2.3(c)) — direct hit.** Coloring our OSM segments and drawing our alternative route *from* per-segment Google durations/intervals is new content based on Google Maps Content (traffic data). The examples are expressly non-exhaustive ("For example"), and (iv)/(vi) show that feeding a Google value into one's own analysis/transformation is the paradigm case. Ephemeral-vs-stored does not matter to (c): the clause bans creating, not storing.
- **Conjunction (§3.2.3(e) + §20.2) — direct hit.** Displaying Google-derived segment colors on/over a non-Google (OSM) map is use "with or near a non-Google Map"/"in conjunction with a non-Google map." §20.1's permission is only for use *without* a Google Map; it does not authorise use on ours.
- **Scraping/caching/index (§3.2.3(a)–(b)) — hit only if retained.** A strictly ephemeral per-request computation that discards raw durations/intervals avoids (a)'index/store' and (b) caching (and §20.3 wouldn't permit caching durations anyway — only lat/lng). But any segment→duration store, pre-fetching segments before user request, or reusing yesterday's values to avoid a bill crosses (a)+(b) immediately. Note the trap: §20.3's lat/lng-only permission implies durations/intervals have **no** caching permission.
- **Snap-derivative — textual + technical.** There is no clause literally named "snap-derivative"; the collision is via (c) (derivative content) plus a fidelity problem: Google's segment-trip may route via different roads than our edge (snapping, one-ways, U-turn suppression), and its intervals index *its* polyline points. Mapping them onto our edge invents a correspondence Google never asserts.
- **Trip vs segment distinction — none in terms, one in docs.** The Terms restrict *content/fields and conjunction*, never trip size, so slicing one trip into N segment-trips does not obviously change the clause analysis; mechanically it multiplies billable calls and errors. The API's own granularity is waypoint-leg ("each leg corresponds to the trip between two waypoints"), so a segment query is legitimately a leg — of a synthetic micro-trip Google never intended to model our edge.
- **Short-segment behaviour — undocumented.** No documented minimum trip length, rounding, or zero-distance handling for `computeRoutes` was found; `duration` vs `staticDuration` for a 50 m segment will typically be equal or noise-dominated, and summing N independent same-`departureTime` predictions ignores that later segments would be traversed later. Treat per-segment sums as an unvalidated estimator, not a Google-sanctioned decomposition.
- **EEA field-suppression — mostly a non-issue technically, a terms shift legally.** EEA Routes adjustments list Functionality Adjustments: **None**; the EEA restriction is that `description`/`steps` may not be used "With any Map" (EEA Service Specific §20.1) — duration/intervals are not named. But EEA billing also *removes* the conjunction clause entirely (see §7), while §3.2.3(c)-equivalent create-content ban survives in the EEA TOS. So EEA billing weakens (e), not (c) — [Routes API adjustments for EEA](https://developers.google.com/maps/comms/eea/routes); [EEA Service Specific Terms](https://cloud.google.com/terms/maps-platform/eea/maps-service-terms); [EEA TOS](https://cloud.google.com/terms/maps-platform/eea)

### Gaps
- No Google-published example or doc blesses querying arbitrary graph edges as micro-trips or summing leg durations across independent calls; the only documented traffic-polyline use colors the returned Google polyline itself — [Request route polylines](https://developers.google.com/maps/documentation/routes/traffic_on_polylines)
- Behaviour for origin≈destination / sub-block segments (zero distance, U-turn routing, `duration==staticDuration`) is not documented; would need empirical testing against the live API (not done here).

## 6. Internal-Only Statistical Use (live/static ratio → multiplier on our own estimate) — Form 6

Model under analysis: one trip-level Routes query per user request; compute `duration/staticDuration` (or similar); feed *only* that ratio into our own documented estimate, displayed number labelled as our estimate with our model shown; raw Google values never displayed or stored.

### Takeaway
This is the *least* collision-prone API form — it avoids scraping/indexing/caching if kept ephemeral, and avoids verbatim display — but it remains **content created from Google Maps Content** on the chapeau of §3.2.3(c), and if the resulting number is shown on/near our OSM map it still touches the conjunction clause. **No text found affirmatively permits it; the only support is silence**, and the surrounding drafting (express index-permissions granted elsewhere) cuts against reading that silence as permission. Labeling the output "our estimate" does not cure (c) — no labeling exception exists in the text.

### Cited Findings
- Ratio inputs exist and are documented: `duration` (traffic-aware ETA) and `staticDuration` (historical-only ETA) are returned together under `TRAFFIC_AWARE*`, and are equal under `TRAFFIC_UNAWARE` — [Set the level of traffic data](https://developers.google.com/maps/documentation/routes/config_trade_offs)
- §3.2.3(c) chapeau bans creating content "based on" Google Maps Content (traffic data included in the definition); examples include using Google values "as an input" for one's own analysis (point-in-polygon) and converting driving times into another medium (synthesized speech) — [Maps Platform Terms §3.2.3](https://cloud.google.com/maps-platform/terms)
- §3.2.3(c)(vii) separately bans using Google Maps Content "to improve machine learning and artificial intelligence models, including to train, test, validate or fine-tune" them — [Maps Platform Terms §3.2.3](https://cloud.google.com/maps-platform/terms)
- §20.1 permits Routes use "without a corresponding Google Map"; §20.2 bars use "in conjunction with a non-Google map" — [Service Specific Terms §20](https://cloud.google.com/maps-platform/terms/maps-service-terms)
- Attribution duty §3.2.2(b): display all Google attribution provided/specified; do not modify/obscure/delete it — [Maps Platform Terms §3.2.2](https://cloud.google.com/maps-platform/terms)
- **Contrast — express derived-use permissions exist elsewhere:** Air Quality API §2.1 permits data in "air quality based routing solutions" and "environmental risk indices"; Pollen API §17.1 likewise permits "risk indices, insights, and forecasts" — [Service Specific Terms §§2, 17](https://cloud.google.com/maps-platform/terms/maps-service-terms)
- **Contrast — conditional derived-metric permission:** Places Aggregate API §14.1 permits creating "Customer Values" from POI Counts only if the value cannot substitute for the counts and cannot be reverse-engineered — [Service Specific Terms §14](https://cloud.google.com/maps-platform/terms/maps-service-terms)
- Routes API (§20) contains **no** permitted-use/derived-index clause of either kind — [Service Specific Terms §20](https://cloud.google.com/maps-platform/terms/maps-service-terms)

### Inferences (clause-by-clause)
- **Does NOT touch, if disciplined:** §3.2.3(a) scraping/index/store and §3.2.3(b) caching — provided one trip-level call per user request, raw `duration`/`staticDuration` used transiently and discarded, no ratio history stored, no pre-fetching. (Any stored ratio time-series re-opens (a)/(b); §20.3 permits caching only lat/lng.)
- **Touches:** §3.2.3(c) chapeau — a displayed ETA that is a mathematical function of Google traffic data is content created based on Google Maps Content, however transformed and however labelled. Examples (iv)/(vi) are the closest analogues: input-to-own-analysis and medium-conversion are both treated as creation.
- **Touches if shown on/near our map:** §3.2.3(e)/§20.2 conjunction. A pure-text result (no map on screen) fits §20.1's "without a corresponding Google Map" better — but (c) still applies there.
- **Borderline:** §3.2.3(c)(vii) ML ban — a *fixed, documented* multiplier computed live per request is weaker; a multiplier *recalibrated/validated* over time from Google responses looks like using Google Content to improve/test/validate our model. Keep the two designs legally distinct.
- **Borderline:** §3.2.3(d) re-creating Google features (traffic-aware ETA on our map) and §3.2.2(b) attribution — presenting a Google-derived number as solely "our estimate" with no Google attribution invites both a (d)(i) "pass off" reading and an attribution breach *if* the number counts as displayed Google Maps Content. The text does not resolve whether a heavily transformed ratio is still "Google Maps Content" for attribution purposes.
- **Textual basis for permission: none found.** The honest statement is "not expressly prohibited in so many words" (no example names a congestion ratio), but (i) the chapeau is general, (ii) Google demonstrably grants index/derived-use permissions expressly where intended (Air Quality, Pollen, Places Aggregate — the latter with anti-substitution conditions that a live/static ratio arguably fails, since it exists precisely to substitute for a traffic ETA), and (iii) §20 grants only "use without a Google Map," not derived-content rights. Silence here is weak support at best.

### Gaps
- Whether Google would treat a transient, never-displayed, never-stored ratio (pure internal computation, number shown only if no map present) differently from a displayed multiplier is unanswered in the texts — see written questions in §8.
- EEA-billing variant noted in §5: conjunction clause removed, `description`/`steps` map restriction only, but create-content ban remains — [EEA Routes adjustments](https://developers.google.com/maps/comms/eea/routes); [EEA TOS](https://cloud.google.com/terms/maps-platform/eea)

## 7. Cross-Cutting: Surface-Retention, Algeria Coverage, EEA Billing Fork

### Takeaway
Forms 1–4 keep Google entirely inside Google's own surface — lawful and frictionless, but **zero bytes return**: the UX consequence is a hard hand-off, not traffic-informed rendering. Forms 5–6 are the only forms that bring data back, and both need API-key Platform Terms compliance. Algeria is fully covered for traffic layer + driving directions per Google's coverage tables; the EEA fork turns on *billing address*, not user location.

### Cited Findings
- Maps URLs "doesn't call a Google API or return response data"; opening a link incurs no charges — [Get Started | Maps URLs](https://developers.google.com/maps/documentation/urls/get-started)
- Coverage (core features table): DZ/Algeria — Traffic Layer ⬤, Driving Directions/Snap to Roads ⬤, Walking ⬤, Biking —, Speed Limits — — [Coverage Details](https://developers.google.com/maps/coverage)
- Coverage caveat printed on that page: it "does not describe feature availability on Google Maps" (consumer product) — [Coverage Details](https://developers.google.com/maps/coverage)
- EEA fork: EEA TOS applies iff the *billing account address* is in the EEA (effective 8 Jul 2025; pre-existing unmodified integrations grandfathered). Algeria is not in the EEA list — [Maps Platform Terms (EEA paragraph)](https://cloud.google.com/maps-platform/terms); [EEA FAQ](https://developers.google.com/maps/comms/eea/faq)
- EEA TOS *removes* three clauses for EEA-billing customers: No Re-Creating Google Products, No Use with Non-Google Maps, No Use in Embedded Vehicle Systems (committed not to reintroduce for 10 years) — [EEA FAQ](https://developers.google.com/maps/comms/eea/faq); [EEA TOS](https://cloud.google.com/terms/maps-platform/eea)
- EEA replacement restrictions are per-API "No Use With any Map" for named fields only (Routes: description/steps) — [EEA Service Specific Terms](https://cloud.google.com/terms/maps-platform/eea/maps-service-terms)
- Departure-time capability itself (API-level) is documented independently of country: future `departureTime` with `TRAFFIC_AWARE*`, trafficModel only under `TRAFFIC_AWARE_OPTIMAL`+`DRIVE` — [config_trade_offs](https://developers.google.com/maps/documentation/routes/config_trade_offs); [traffic-model](https://developers.google.com/maps/documentation/routes/traffic-model)

### Inferences
- Plain UX consequence of Forms 1–4: we can promise "see live traffic for this trip in Google Maps," pre-filled origin/destination/waypoints — but the user leaves our map, sees *current* (not future-departure) conditions, cannot be shown a departure-time prediction from us, and we learn nothing from the visit. Any in-app claim like "Zahma estimate at 08:00 departure" cannot be sourced from these forms.
- For Algeria specifically, deep links work wherever consumer Google Maps works; Platform coverage confirms traffic layer + driving directions are available (good quality) for DZ — so the hand-off destination is functional in Algerian cities, even though the *prediction-at-departure-time* feature cannot be pre-set by URL.
- Billing-address geography is a lever Google itself created: an EEA-billing project escapes the conjunction clause but not create-content; a non-EEA (e.g. Algerian) billing project is under the full §3.2.3(e)+§20.2 regime. Choosing billing geography to dodge a clause would be a legal-advice question, not an engineering one — flagged, not recommended here.

### Gaps
- City-level (e.g. Algiers vs rural wilayas) traffic-prediction quality/footfall thresholds are not published; coverage is country-level only — [Coverage Details](https://developers.google.com/maps/coverage)

## 8. Written Questions That Would Settle Forms 5 and 6

### Takeaway
Each open point maps to a single yes/no Google can answer in writing; until answered, Forms 5–6 should be treated as unpermitted-but-arguable, not permitted-by-silence.

### Cited Findings
- (No source asserts permission for either form; the questions below are formulated from the clause texts cited in §5–§6 — [Maps Platform Terms §3.2.3](https://cloud.google.com/maps-platform/terms); [Service Specific Terms §20](https://cloud.google.com/maps-platform/terms/maps-service-terms))

### Inferences — suggested questions to Google
**For Form 5 (per-segment):**
1. "May we issue one `computeRoutes` call per road segment of our own graph (segment endpoints as origin/destination, `TRAFFIC_AWARE_OPTIMAL`, future `departureTime`), discard raw responses after use, and color our segments / draw our alternative route based on the returned `duration` and `speedReadingIntervals`? If not, which clause prohibits it — §3.2.3(c), (e), or §20.2?"
2. "Is there any minimum trip length or condition under which `duration`/`staticDuration`/`speedReadingIntervals` are not returned for very short trips?"
3. "Does Google consider summing durations across independent per-segment calls a permitted use of returned fields?"

**For Form 6 (ratio multiplier):**
4. "May we compute, per user request, the transient ratio `duration/staticDuration` from a single trip-level call, discard both values immediately, and display only our own ETA = ownBase × ratio, labelled as our estimate with our model documented (no Google values shown, nothing stored)? Does §3.2.3(c) prohibit this transformed, non-verbatim use?"
5. "If the multiplier is periodically recalibrated from prior Google responses, does §3.2.3(c)(vii) (ML improvement/testing/validation) apply?"
6. "Does displaying the resulting number on/next to a non-Google map violate §3.2.3(e)/§20.2 (non-EEA billing), and would attribution be required even though no Google field is displayed verbatim (§3.2.2(b))?"
7. "Does the answer differ for an EEA-billing project, given removal of the conjunction clause and the EEA 'description/steps With any Map' restriction?"

### Gaps
- No published Google guidance, FAQ, or example addressing derived congestion indices, per-segment micro-trip querying, or ratio-based multipliers was found in the Routes/Terms documentation searched; Air Quality/Pollen/Places Aggregate clauses are the nearest (contrasting) precedents — [Service Specific Terms](https://cloud.google.com/maps-platform/terms/maps-service-terms)
