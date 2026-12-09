# Integration models combining a departure advisor ("when should I leave and which route?") with Google Maps live traffic

Scope: six models other than a standalone app on own map tiles. Technical possibility is separated from legal permission throughout. State as of December 2026. Pilot corridor context: Algeria, Algiers ↔ Khemis Miliana.

## Key Question 1 — Does TrafficLayer / Routes API provide PREDICTED traffic for a future departure, or only current? What exactly does Routes API return?

### Takeaway
Routes API (`computeRoutes`) is the only official Google surface that answers "depart now vs in 1–2 hours": with a future `departureTime` it returns a traffic-modelled duration (historical + live blended by closeness to now). TrafficLayer (JS/Android/iOS) has no departure-time parameter at all — it is a current-conditions visual layer only.

### Cited Findings
- TrafficLayer "modify the base map layer to display current traffic conditions" and "add real-time traffic information (where supported)… Traffic information is refreshed frequently, but not instantly. Rapid consecutive requests for the same area are unlikely to yield different results" — [Traffic, Transit, and Bicycling Layers | Maps JavaScript API](https://developers.google.com/maps/documentation/javascript/trafficlayer)
- Routes API traffic-model page: "If your departure time is in the future, include the time using the `departure_time` parameter. If you don't specify a departure time, it defaults to now"; requires `routingPreference: TRAFFIC_AWARE_OPTIMAL` (TRAFFIC_UNAWARE/TRAFFIC_AWARE are "incompatible with the `trafficModel` parameter"); models are `BEST_GUESS` (default, "best estimate… given what is known about both historical traffic conditions and live traffic. Live traffic becomes more important the closer the `departure_time` is to now"), `PESSIMISTIC` (historical bad-traffic days, longer) and `OPTIMISTIC` (historical good-traffic days, shorter) — [Specify the traffic model type to use | Routes API](https://developers.google.com/maps/documentation/routes/traffic-model)
- Routes API notes `BEST_GUESS` prediction "may be shorter than `OPTIMISTIC` or longer than `PESSIMISTIC`, due to the way `BEST_GUESS` integrates live traffic information" — [Specify the traffic model type to use | Routes API](https://developers.google.com/maps/documentation/routes/traffic-model)
- `computeRoutes` request fields include `departureTime` (defaults to request time), `routingPreference`, `trafficModel`, `computeAlternativeRoutes`, and `extraComputations` including `TRAFFIC_ON_POLYLINE` — [Method: computeRoutes | Routes API](https://developers.google.com/maps/documentation/routes/reference/rest/v2/TopLevel/computeRoutes)
- `computeRoutes` response: up to three routes when alternatives requested; first entry is most recommended — [Method: computeRoutes | Routes API](https://developers.google.com/maps/documentation/routes/reference/rest/v2/TopLevel/computeRoutes)
- Route fields: `duration` (traffic-aware when routing preference is TRAFFIC_AWARE/TRAFFIC_AWARE_OPTIMAL; equals `staticDuration` when TRAFFIC_UNAWARE), `staticDuration` ("duration of travel through the route without taking traffic conditions into consideration"), `distanceMeters`, encoded polyline — [Method: computeRoutes | Routes API](https://developers.google.com/maps/documentation/routes/reference/rest/v2/TopLevel/computeRoutes)
- Leg steps expose only `staticDuration` (no per-step traffic duration); traffic density per segment is exposed only at leg level via `speedReadingIntervals`, and only when `extraComputations` includes `TRAFFIC_ON_POLYLINE` with a traffic-aware routing preference — [Method: computeRoutes | Routes API](https://developers.google.com/maps/documentation/routes/reference/rest/v2/TopLevel/computeRoutes); [Package google.maps.routing.v2](https://developers.google.com/maps/documentation/routes/reference/rpc/google.maps.routing.v2)
- `SpeedReadingInterval` is a categorical "traffic density indicator on a contiguous segment of a polyline" (`Speed` enum such as NORMAL/SLOW), not a numeric speed or duration series — [Package google.maps.routing.v2](https://developers.google.com/maps/documentation/routes/reference/rpc/google.maps.routing.v2)
- Legacy Directions API equivalent: `traffic_model=best_guess` (default) returned `duration_in_traffic`, "best estimate of travel time given what is known about both historical traffic conditions and live traffic. Live traffic becomes more important the closer the `departure_time` is to now" — [Getting directions through the Directions API (Legacy)](https://developers.google.com/maps/documentation/directions/get-directions)

### Inferences
- A departure advisor built on Routes API works by issuing the same origin/destination query at multiple `departureTime` values (now, +1h, +2h, …) and comparing `duration` (traffic-modelled) against `staticDuration`. That is exactly the documented future-departure use case, so granularity of 1–2 hours is well inside the supported pattern; no polling/storage is needed to answer, only parallel ephemeral queries.
- There is no official field named `trafficDensity` returning a numeric density/speed time-series in Routes API v2 as documented; the closest is the categorical `speedReadingIntervals` on the requested route's polyline, and steps carry no traffic duration at all. Any per-segment historical speed profile must therefore be built from repeated `duration` observations — which the terms restrict (see Models 1–2 below) — or from non-Google sources.
- Cost scales linearly with the number of candidate departure times probed per user query (each is a separate billable `computeRoutes` call); this is an inference from the per-request API shape, not a priced quote — pricing was not verified in this research.

### Gaps
- No reliable source found on the maximum future horizon for drive `departureTime` prediction accuracy decay (documentation states transit past-times are restricted to TRANSIT mode, implying future drive times are accepted, but gives no accuracy-vs-horizon curve) — [Method: computeRoutes | Routes API](https://developers.google.com/maps/documentation/routes/reference/rest/v2/TopLevel/computeRoutes)
- No reliable source found confirming whether `speedReadingIntervals` reflects the modelled future departure time or only current conditions when `departureTime` is in the future.

## Key Question 2 — Model 1: Own PWA/app embedding Maps JavaScript API with TrafficLayer + own overlay computations on top

### Takeaway
Technically straightforward and the most clearly licensed display model — provided the overlay's numbers come from your own data or your own paid Routes API calls, not from extracting values out of the TrafficLayer tiles. By itself TrafficLayer cannot answer "depart in 1–2 hours"; that requires Routes API calls alongside it.

### Cited Findings
- (a) How it works: `new TrafficLayer(); trafficLayer.setMap(innerMap)` overlays real-time traffic on a Google base map in your own page/app — [Traffic, Transit, and Bicycling Layers | Maps JavaScript API](https://developers.google.com/maps/documentation/javascript/trafficlayer)
- (a) Custom overlays on a Google map are a documented JavaScript API pattern (e.g. `USGSOverlay` sample demonstrating/gmp-map custom overlays) — [Custom Overlays | Maps JavaScript API](https://developers.google.com/maps/documentation/javascript/customoverlays)
- (b) Powered by: Maps JavaScript API `TrafficLayer` (visual layer only; no numeric traffic API is exposed by this class) — [Traffic, Transit, and Bicycling Layers | Maps JavaScript API](https://developers.google.com/maps/documentation/javascript/trafficlayer)
- (c) Platform Terms §3.2.3(a): "Customer will not export, extract, or otherwise scrape Google Maps Content for use outside the Services… will not: (i) pre-fetch, index, store, reshare, or rehost Google Maps Content outside the services" — [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms)
- (c) Platform Terms §3.2.3(b): "Customer will not cache Google Maps Content except as expressly permitted under the Maps Service Specific Terms" — [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms)
- (c) Platform Terms §3.2.2(b): customer must display Google attribution and "will not modify, obscure, or delete such attribution" — [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms)
- (c) Platform Terms §3.2.3(e): "Customer will not use the Google Maps Core Services with or near a non-Google Map in a Customer Application" — satisfied here because the map is Google's — [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms)
- (e) Future prediction: TrafficLayer has no departure-time parameter and displays "current traffic conditions" — [Traffic, Transit, and Bicycling Layers | Maps JavaScript API](https://developers.google.com/maps/documentation/javascript/trafficlayer)

### Inferences
- Legal fragility is low for display, high only if the design slides into computer-vision extraction of speeds from traffic tiles or storing tile-derived congestion into your own database: that is precisely "export, extract, or otherwise scrape" (§3.2.3(a)) and "create content based on Google Maps Content" (§3.2.3(c)).
- The overlay numbers should therefore originate from (i) your own sensors/users, or (ii) your own Routes API `computeRoutes` results (whose display on a Google map is compliant; displaying them on a non-Google map is not — see Model 2). Inference from §3.2.3(a)+(e) read together.
- Model 1 alone answers "which route is congested now" visually; "leave now vs in 1–2 hours" additionally needs Model 2 queries. The two compose cleanly in one PWA.

### Gaps
- No reliable source found on whether Google considers derived congestion estimates computed at runtime from TrafficLayer pixels (never stored/exported) to be "extraction" under §3.2.3(a); the text prohibits extraction "for use outside the Services", and an on-map overlay arguably stays inside the Services — untested interpretation, flagged for legal review.

## Key Question 3 — Model 2: Own app calling Routes API per user query with departureTime, ephemeral use only, returning only a recommendation/durations

### Takeaway
This is the strongest legal model for the advisor itself: Service Specific Terms expressly permit using Routes API content "without a corresponding Google Map". The hard limits are ephemeral use — no stored segment database, no caching beyond lat/lng, no ML training on the content — and a residual ambiguity in the "no re-creating Google products" clause because Google Maps itself has a "best time to leave" feature.

### Cited Findings
- (a) How it works: per user query, the app (backend) calls `POST https://routes.googleapis.com/directions/v2:computeRoutes` with origin/destination, `travelMode: DRIVE`, `routingPreference: TRAFFIC_AWARE_OPTIMAL`, a chosen `trafficModel`, and candidate `departureTime` values; returns `routes[].duration` vs `staticDuration` and alternatives — [Method: computeRoutes | Routes API](https://developers.google.com/maps/documentation/routes/reference/rest/v2/TopLevel/computeRoutes); [Specify the traffic model type to use | Routes API](https://developers.google.com/maps/documentation/routes/traffic-model)
- (b) Powered by: Routes API (successor to legacy Directions API, which had the equivalent `departure_time` + `traffic_model` + `duration_in_traffic` pattern) — [Getting directions through the Directions API (Legacy)](https://developers.google.com/maps/documentation/directions/get-directions)
- (c) Service Specific Terms §20.1: "Customer may use Google Maps Content from the Routes API in Customer Applications without a corresponding Google Map" — [Google Maps Platform Service Specific Terms](https://cloud.google.com/maps-platform/terms/maps-service-terms)
- (c) Service Specific Terms §20.2: "Customer must not use Google Maps Content from the Routes API in conjunction with a non-Google map" (display constraint, not a query constraint) — [Google Maps Platform Service Specific Terms](https://cloud.google.com/maps-platform/terms/maps-service-terms)
- (c) Service Specific Terms §20.3: caching permission for Routes API is limited to "latitude and longitude values… up to 30 consecutive calendar days, after which Customer must delete the cached latitude and longitude values" — durations/polylines are not listed as cacheable content — [Google Maps Platform Service Specific Terms](https://cloud.google.com/maps-platform/terms/maps-service-terms)
- (c) Platform Terms §3.2.3(a) No Scraping / §3.2.3(b) No Caching (except as expressly permitted) — [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms)
- (c) Platform Terms §3.2.3(c): "Customer will not create content based on Google Maps Content… (vii) use Google Maps Content to improve machine learning and artificial intelligence models, including to train, test, validate or fine-tune the models" — [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms)
- (c) Platform Terms §3.2.3(d): "Customer will not use the Services to create a product or service with features that are substantially similar to or that re-create the features of another Google product or service. Customer's product or service must contain substantial, independent value and features beyond the Google products or services… (ii) use the Google Maps Core Services to create a substitute of the Google Maps Core Services, Google Maps, or Google Maps mobile apps, or their features" — [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms)
- (c) Platform Terms §5: Google may suspend service for §3.2 violations immediately, or after 24 hours' notice for AUP violations — [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms)
- (e) Future prediction: yes — documented future `departureTime` with BEST_GUESS/PESSIMISTIC/OPTIMISTIC modelled `duration` — [Specify the traffic model type to use | Routes API](https://developers.google.com/maps/documentation/routes/traffic-model)

### Inferences
- Ephemeral per-user-query use (compute, show recommendation, discard) fits §20.1 and the license grant; building a persistent historical segment-speed database by repeatedly polling Routes API and storing `duration` values would collide with §3.2.3(a) (store/index outside the Services), §3.2.3(b)/§20.3 (no caching permission for durations), and §3.2.3(c)(vii) if fed to ML. The product design constraint is therefore: Google data may *answer* a query, not *become* your dataset. Your own learned profile must come from non-Google observations (e.g. your users' GPS traces with consent, public sensors) — inference from the three clauses read together.
- §3.2.3(d) recreation risk is real but mitigated by the same clause's "substantial, independent value" proviso: a corridor-specific advisor (fixed Algiers↔Khemis Miliana pilot, own historical profile, own user corpus) is not a Google Maps substitute; a generic clone of "best time to leave" would be closer to the prohibited pattern. Google Maps' own feature is documented as using "real-time and historical traffic data to suggest the best departure time" — [Google Maps now can tell you the best time of day to travel](https://www.theverge.com/2017/7/14/15973384/google-maps-update-travel-time-when-to-leave-directions-android). No ruling found on where Google draws this line for third parties (see Gaps).
- Attribution (§3.2.2(b)) still applies to displayed durations even without a map.

### Gaps
- No reliable source found of Google enforcement (or explicit approval) against a third-party departure-time advisor built on Directions/Routes API; the §3.2.3(d) boundary for this exact feature is untested in public sources.
- Whether showing a *derived* recommendation ("wait 60 min, saves ~12 min") counts as "creating content based on Google Maps Content" under §3.2.3(c) is not addressed in documentation; the prohibition's examples target digitizing roads, converting times to speech, and ML training — departure recommendation is not listed — [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms).

## Key Question 4 — Model 3: Browser extension augmenting google.com/maps (overlay panel, reading durations from Directions panel/DOM or network responses)

### Takeaway
Technically feasible and precedented in form (extensions that augment Google Maps directions planning exist in the Chrome Web Store), but legally the greyest of the six: you are not a Maps Platform customer in this model, so the consumer Maps Additional Terms govern, and they prohibit creating a new product/service based on Google Maps and copying its content. A free, user-side, no-storage, no-redistribution extension is the least exposed configuration; any server-side collection or storage of extracted durations crosses into prohibited scraping.

### Cited Findings
- (a) How it works: a content script on `google.com/maps` reads the visible Directions panel durations (DOM text) or intercepts the page's own XHR/fetch responses, then renders an overlay panel; multiple candidate departures would require either manipulating Maps' own "depart at" setting or issuing your own API calls — no official API is involved in the DOM-reading variant.
- (b) Powered by: consumer google.com/maps web app (no Maps Platform API); any self-issued future-departure queries would separately fall under Model 2.
- (c) Google Maps End User Additional Terms §2 (last modified Jan 27 2026): users "may not (or allow those acting on your behalf to): 1. redistribute or sell any part of Google Maps or create a new product or service based on Google Maps; 2. copy the content (unless otherwise permitted…); 3. mass download or create bulk feeds of the content; 4. use Google Maps to create or augment any other mapping-related dataset… for use in a service that is a substitute for, or a substantially similar service to, Google Maps" — [Google Maps End User Additional Terms of Service](https://www.google.com/help/terms_maps/)
- (c) Chrome Web Store policies contain no general clause in the fetched text banning modification of third-party sites; applicable constraints are single-purpose, narrow permissions, Limited Use for user data ("Extensions may only collect, use, or transmit user data that is necessary for the extension's disclosed single purpose… Collection and use of web browsing activity is prohibited, except to the extent required for a user-facing feature described prominently…"), and IP/misleading-behaviour rules — [Chrome Web Store Developer Program Policies](https://developer.chrome.com/docs/webstore/program-policies/policies)
- Precedent (form): "Google Maps Extended Routes" is listed in the Chrome Web Store and on Firefox Add-ons; it "Improves Google Maps routes planning: editing, optimization and export features", extends routes beyond 10 stops, and exports GPX/KML — [Google Maps Extended Routes - Chrome Web Store](https://chromewebstore.google.com/detail/google-maps-extended-rout/okeampldbdmpachkggljgpngbooaclal?hl=en); [Google Maps Extended Routes](https://gmaps-extended-routes.pages.dev/)
- (e) Future prediction: DOM readout gives only what the user's own Maps session computed (including Maps' own depart-at/arrive-by setting, which the user controls); the extension cannot obtain future-departure predictions beyond what google.com/maps itself renders unless it makes its own Model-2 API calls — inference from (a)/(b) above.

### Inferences
- Fragility is high: google.com/maps is an obfuscated SPA with unstable DOM hooks, and its data layer uses undocumented protobuf endpoints (see Scraping section) — any DOM/network parsing breaks silently on Google's frequent front-end changes. Maintenance cost is continuous, not one-off.
- Legal exposure scales with what the extension does with read data: (i) purely local, transient display to the same user who generated it — weakest violation theory, arguably personal use of a screen the user already sees; (ii) sending durations to your server, storing them, aggregating across users, or showing them off-site — squarely within consumer Terms §2.1/§2.4 and, by analogy, Platform §3.2.3(a) scraping. Distribution via the Chrome Web Store adds store-policy review risk (IP, misleading behaviour, Limited Use) even though no fetched clause bans site augmentation per se.
- Precedent shows Google tolerates (does not feature-remove) at least one long-lived directions-augmenting extension, but that extension manipulates *user-entered waypoints*, not harvested traffic durations; tolerance of the form does not establish permission for duration extraction — inference, flagged as gap below.

### Gaps
- No reliable source found of an existing extension that computes a departure recommendation by reading google.com/maps durations from the DOM/network, nor of any enforcement action against such an extension. Precedent is for the augmentation form only.
- No reliable source found (in fetched Chrome policies) of a clause specifically permitting or prohibiting DOM modification of a third party's site; assessment relies on the consumer Maps Terms plus general store policies.

## Key Question 5 — Model 4: Android/iOS app using Google Maps SDK with traffic layer enabled

### Takeaway
Mobile twin of Model 1: officially supported, display-only, current-conditions. `setTrafficEnabled()` / `isTrafficEnabled` toggles the layer; there is no mobile-SDK API returning traffic data or future-departure predictions, so the advisor logic still needs backend Routes API calls (Model 2) — which is permitted without a map.

### Cited Findings
- (a)/(b) Android: "Set up the traffic layer… You can enable and disable the traffic layer by calling the setTrafficEnabled() method" — [Configure a map | Maps SDK for Android](https://developers.google.com/maps/documentation/android-sdk/configure-map)
- (b) iOS: `GMSMapView.isTrafficEnabled: Bool { get set }` — [GMSMapView | Maps SDK for iOS](https://developers.google.com/maps/documentation/ios-sdk/reference/objc/Classes/GMSMapView)
- (d) Fragility/limits: in Android Lite Mode the traffic layer is unsupported — "`GoogleMap.setTrafficEnabled()` is not supported in lite mode" — [Lite Mode | Maps SDK for Android](https://developers.google.com/maps/documentation/android-sdk/lite)
- (c) Same Platform Terms constraints as Model 1 apply (no scraping/extraction §3.2.3(a), attribution §3.2.2(b), no non-Google-map mixing §3.2.3(e); Service Specific Terms for Maps SDK for Android add vehicle-embedded/safety exceptions not relevant to a phone app) — [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms); [Google Maps Platform Service Specific Terms](https://cloud.google.com/maps-platform/terms/maps-service-terms)
- (e) Future prediction: none from the SDK layer itself (current visual traffic only); future prediction must come from Routes API calls — [Configure a map | Maps SDK for Android](https://developers.google.com/maps/documentation/android-sdk/configure-map)

### Inferences
- Legally the cleanest mobile display path; fragility is low (stable SDK toggles) except Lite Mode and region coverage. The advisor recommendation UI can sit beside the SDK map with numbers supplied by your backend's Model-2 calls (displayed on a Google map, so §20.2 is satisfied).
- Note Platform Terms §3.2.3(d)(iv) separately prohibits combining Directions API + Geolocation API + Maps SDK for Android "to create real-time navigation functionality substantially similar to… Google Maps for Android" — a departure *advisor* (pre-trip advice, no turn-by-turn) is not real-time navigation, but building in-trip rerouting guidance from that combination would raise this clause — inference from clause text.

### Gaps
- No reliable source found on traffic-layer refresh latency or Algeria-specific layer quality on mobile SDKs (country-level coverage only; see Algeria section).

## Key Question 6 — Model 5: Android app observing traffic via Accessibility / on-device signals from Google Maps or Waze

### Takeaway
Technically possible on Android (read the other app's accessibility node tree / window content), precedented only generically (screen-text utilities), and legally the weakest model: Google Play restricts the AccessibilityService API to disability-assistance purposes with a declaration regime, and reading another app's traffic UI to build a competing advisor additionally implicates Google's consumer Maps/Waze terms. There is no iOS equivalent.

### Cited Findings
- (a) How it works (generic mechanism): an `AccessibilityService` can read window content of other apps — forum precedent describes using it "to read window content (using accessibilityService) and evoking UI using draw over other app", citing existing apps such as Universal Copy that copy text from the visible screen — [How to read window content using accessibility service](https://stackoverflow.com/questions/35842762/how-to-read-window-content-using-accessibilityservice-and-evoking-ui-using-dra)
- (c) Play policy: "Only services that are designed to help people with disabilities access their device or otherwise overcome challenges stemming from their disabilities are eligible to declare that they are accessibility tools"; all apps targeting Android 12+ using AccessibilityService must complete the Permission Declaration Form — [Use of the AccessibilityService API | Play Console Help](https://support.google.com/googleplay/android-developer/answer/10964491?hl=en)
- (c) Play policy: non-accessibility-tool apps need prominent in-app disclosure and affirmative consent (cannot be only in privacy policy/terms), must re-declare on changes, and "Deceptive and non-declared uses of these APIs may result in a suspension of your app and/or termination of your developer account" — [Use of the AccessibilityService API | Play Console Help](https://support.google.com/googleplay/android-developer/answer/10964491?hl=en)
- (c) Play policy automation guidance: autonomous initiation/planning/execution of actions via Accessibility API is "strictly prohibited" for non-accessibility tools; deterministic rule-based automation ("If Trigger X occurs, perform Action Y") is the permitted shape — [Use of the AccessibilityService API | Play Console Help](https://support.google.com/googleplay/android-developer/answer/10964491?hl=en)
- (c) Consumer Maps Terms §2 prohibits creating a new product/service based on Google Maps and copying its content (see Model 3) — [Google Maps End User Additional Terms of Service](https://www.google.com/help/terms_maps/)
- (e) Future prediction: only what the observed app itself displays; Google Maps/Waze screens show current ETA and, in Google Maps, user-set depart-at results — an accessibility reader cannot extract future-departure predictions the app has not rendered. Inference from the read-only nature of the mechanism.

### Inferences
- Even with a truthful Play declaration ("App functionality", location/app-activity data), a traffic-reading purpose is not an accessibility purpose; approval is discretionary and revocable, and the observed-app reading additionally builds a product "based on Google Maps" under consumer Terms §2.1. Double exposure (store policy + Maps terms) with no contractual entitlement (unlike Models 1/2/4) makes this the most fragile model legally.
- Technical fragility is also high: node-tree structure, view IDs, and text formats of Google Maps/Waze change with app updates and locales (Arabic/French UI in Algeria), and the reader must run while the user is inside the other app, giving fragmented, session-bound observations rather than pollable data.

### Gaps
- No reliable source found of a shipped app specifically harvesting Google Maps/Waze traffic ETAs via AccessibilityService, nor of enforcement against one. Generic screen-reading utilities are precedented; traffic-specific use is not verified.
- Waze-specific terms text was not retrieved in this research; Waze exposure is assessed by analogy to the Google Maps consumer terms only — treat as unverified for Waze.

## Key Question 7 — Model 6: Embedding Google Maps via iframe/embed + sidecar advisor (manual origin/destination entry) — what can the sidecar legally get?

### Takeaway
The embed is a display-only, cross-origin iframe: the sidecar receives no route, duration, or traffic data back from it. Everything the sidecar "gets" must be either user-entered or legitimately self-obtained via its own paid API calls (Model 2). Legally clean if the sidecar treats the embed as a picture window and keeps all Google-sourced numbers ephemeral.

### Cited Findings
- (a)/(b) Embed API: "To use the Maps Embed API, you must include an API key with all API requests"; "Maps Embed usage is available at no charge"; "There are no short-term… or long-term… limits on the Maps Embed API" — [Maps Embed API Usage and Billing](https://developers.google.com/maps/documentation/embed/usage-and-billing)
- (c) Embed usage page defers to Platform Terms §3 License Restrictions for allowed usage — [Maps Embed API Usage and Billing](https://developers.google.com/maps/documentation/embed/usage-and-billing)
- (c) Platform Terms §3.2.3(a)/(b) no-scraping/no-caching and §3.2.2(b) attribution apply to embedded content — [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms)
- The embed URL itself is built by the host from host-supplied parameters (place/directions modes take origin/destination strings the host already knows), per the Embed API usage model described on the billing page — [Maps Embed API Usage and Billing](https://developers.google.com/maps/documentation/embed/usage-and-billing)
- (e) Future prediction: none obtainable from the iframe; any depart-now-vs-later computation needs separate Routes API calls (Model 2) — inference from the embed being a rendered view with no documented data-return channel.

### Inferences
- Data the sidecar can legally use: (1) user-entered origin/destination and preferences (yours); (2) results of its own Routes/Geocoding API calls made under its own API key, used ephemerally per Model 2 (displayed as text, or on a Google map — not pasted onto non-Google tiles per §20.2/§3.2.3(e)); (3) anything the user voluntarily pastes/types from the embedded view (user-provided data). Data it cannot get: structured route/traffic values out of the iframe — the browser's same-origin boundary blocks DOM/network inspection by the host page, and attempting to circumvent that (e.g. proxying google.com/maps HTML) converts the model into scraping.
- Attorney-review point: showing Routes-derived durations *next to* an embedded Google map is use "with" a Google map, satisfying §20.2; the same numbers rendered over OSM/Mapbox tiles would violate §20.2 + §3.2.3(e). Inference from clause text.

### Gaps
- Whether the Embed API directions mode supports a traffic layer or depart-at parameter callable by the host was not confirmed in fetched documentation; treat embed as current-view-only until verified.
- No reliable source found on embed-specific attribution mechanics beyond the general §3.2.2(b) duty.

## Key Question 8 — Precedents and enforcement history across models

### Takeaway
Precedent is strong for official-API models (1/2/4/6 are documented, mainstream patterns) and for the extension-augmentation *form* (Model 3), weak-to-absent for duration extraction (Models 3/5). Enforcement terms are explicit (suspension/termination clauses); no specific public case of a departure-advisor or Maps-augmenting extension being punished was found.

### Cited Findings
- Official-API precedent: TrafficLayer, mobile traffic toggles, Embed API, and Routes `departureTime` are all first-party documented features with samples — [Traffic Layer docs](https://developers.google.com/maps/documentation/javascript/trafficlayer); [Android configure-map](https://developers.google.com/maps/documentation/android-sdk/configure-map); [Embed usage](https://developers.google.com/maps/documentation/embed/usage-and-billing); [Routes traffic model](https://developers.google.com/maps/documentation/routes/traffic-model)
- Extension-form precedent: Google Maps Extended Routes remains listed in Chrome Web Store and Firefox Add-ons, augmenting google.com/maps route planning (waypoint limits, optimization, GPX/KML export) — [Chrome Web Store listing](https://chromewebstore.google.com/detail/google-maps-extended-rout/okeampldbdmpachkggljgpngbooaclal?hl=en); [Firefox Add-ons listing](https://addons.mozilla.org/en-US/firefox/addon/google-maps-extended-routes/)
- Platform enforcement machinery: §5.1 (AUP violation → notice, cure within 24 hours or suspension), §5.2 (immediate suspension for §3.2/license or data-protection violations), §10.2 (termination for material breach after 30-day cure), §10.4 (termination for convenience on 30 days' notice) — [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms)
- Platform FAQ states: "Google reserves the right to suspend or terminate your use of the service at any time, so read the Maps APIs Terms carefully" — [Google Maps Platform FAQ](https://developers.google.com/maps/faq)
- Chrome Web Store enforcement: removals are notified, "permanent unless you submit a revision to fix the issue", one appeal permitted; serious/repeated violations → developer-account suspension/ban; enforcement-circumvention → immediate termination — [Chrome Web Store Developer Program Policies](https://developer.chrome.com/docs/webstore/program-policies/policies)
- Google itself ships the target feature (consumer "best time to leave" using real-time + historical data) — [The Verge (2017)](https://www.theverge.com/2017/7/14/15973384/google-maps-update-travel-time-when-to-leave-directions-android)

### Inferences
- Absence of a found enforcement case cuts both ways: it suggests Google has not (publicly) punished departure-advisor-style official-API use — consistent with §20.1 expressly permitting no-map Routes use — but provides no safe harbour for Models 3/5 extraction, where the governing texts are prohibitions without a documented permission clause.

### Gaps
- No reliable sources found for: specific API keys revoked for storing Directions/Routes results; specific Chrome extensions removed for reading Google Maps durations; any Google statement approving/disapproving third-party "departure advisor" products under §3.2.3(d). Enforcement history for this exact product shape is undocumented in sources retrieved.

## Key Question 9 — Scraping google.com/maps: ToS wording and technical fragility

### Takeaway
Both governing texts ban it in plain terms (Platform §3.2.3(a) "No Scraping"; consumer Terms §2.2–2.4 copy/bulk-feed/dataset bans), and the consumer web app's data layer is an undocumented protobuf protocol — technically brittle by construction. Scraping is not a grey-area shortcut to traffic data; it is the prohibited path for Models 3/5/server-side variants.

### Cited Findings
- Platform Terms §3.2.3(a): "Customer will not export, extract, or otherwise scrape Google Maps Content for use outside the Services. For example, Customer will not: (i) pre-fetch, index, store, reshare, or rehost Google Maps Content outside the services; (ii) bulk download Google Maps tiles, Street View images, geocodes, directions, distance matrix results…" — [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms)
- Consumer Maps Additional Terms §2: no redistributing/selling or creating a new product based on Google Maps; no copying content; no mass download/bulk feeds; no creating/augmenting mapping datasets for substitute services — [Google Maps End User Additional Terms of Service](https://www.google.com/help/terms_maps/)
- Technical character: Google Maps web traffic uses protobuf messages with "no public documentation whatsoever… a reverse engineerable protocol", requiring reverse-engineering Google's JS serialization code to parse — [How I found a $5,000 Google Maps XSS (by fiddling with Protobuf)](https://medium.com/@marin_m/how-i-found-a-5-000-google-maps-xss-by-fiddling-with-protobuf-963ee0d9caff)
- Scraper practice still depends on hand-maintained opaque `pb` request tokens (e.g. the `tbm=map` endpoint parameter strings in current scraping guides), illustrating churn fragility — [Google Maps Scraper: How to Scrape Google Maps for Leads (2026)](https://scrape.do/blog/google-maps-scraping/)
- Platform Terms §3.2.1(a) additionally bars reverse engineering/decompiling the Services (source-code extraction) for Platform customers — [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms)

### Inferences
- Any component that parses google.com/maps network/DOM traffic to obtain durations (Models 3-network variant, any server-side poller) sits under both the consumer §2 bans and, if done with a Platform key/account, §3.2.3(a) + §3.2.1(a). The extension-on-user's-own-screen variant (Model 3-DOM) is the only scraping-adjacent shape with a colourable personal-use argument, and even that fails §2.1's "create a new product or service based on Google Maps" wording when distributed as a product.

### Gaps
- No reliable source found confirming that current maps.google.com endpoints are signature-protected (signed URLs/tokens required server-side) as of 2026; sources confirm undocumented protobuf + opaque `pb` parameters and active maintenance burden, not a specific signature mechanism. Treat "signature-protected" as unverified.
- No retrieved source quantifies breakage frequency of maps.google.com scrapers; fragility assessment is qualitative (undocumented protocol + token churn).

## Key Question 10 — Geographic coverage: Algeria (Algiers ↔ Khemis Miliana pilot)

### Takeaway
On Google's own country table, Algeria (DZ) is marked ● (good availability) for both Traffic Layer and Driving Directions — the pilot corridor is inside the officially supported footprint for Models 1, 2, and 4. Country-level marks say nothing about segment-level traffic-data quality on the specific highway/expressway, which remains to be validated empirically.

### Cited Findings
- Coverage legend: ⬤ = "feature is available in the area, with good data quality and availability"; ◯ = approximate; — = not available/low quality — [Coverage | Google Maps Platform](https://developers.google.com/maps/coverage)
- DZ row: Traffic Layer ⬤, Driving Directions / Snap to Roads ⬤, Geocoding ⬤, Walking Directions ⬤ (Biking —, Speed Limits —) — [Coverage | Google Maps Platform](https://developers.google.com/maps/coverage)
- Coverage page caution: "This page does not describe feature availability on Google Maps" (consumer app) — it describes Maps Platform API/SDK coverage, which is the relevant surface for Models 1/2/4 — [Coverage | Google Maps Platform](https://developers.google.com/maps/coverage)
- TrafficLayer documentation likewise limits the layer to "select regions" and "where supported" — [Traffic, Transit, and Bicycling Layers](https://developers.google.com/maps/documentation/javascript/trafficlayer)

### Inferences
- For the pilot: Models 1/2/4 are geographically viable per Google's table; Model 6 embed viability follows the map tiles (DZ Map Tiles 2D ⬤ in the same table). The open empirical question is whether `duration` diverges meaningfully from `staticDuration` on Algiers↔Khemis Miliana at peak hours (i.e. traffic signal exists), and whether BEST_GUESS future predictions are stable — testable with a handful of Model-2 probes before building anything.

### Gaps
- No reliable source found on sub-country (wilaya/corridor) traffic-layer quality, probe-vehicle density, or historical-traffic depth for Algeria; coverage is published only at country level.
- Whether Algeria's driving-directions quality mark (⬤) extends to the specific expressway segments and interchanges of the pilot route is unverified in sources; requires live API probing.
