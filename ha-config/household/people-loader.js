// ------------------------------------------------------------------------------
// File: ha-config/household/people-loader.js
// Project: home-assistant-setup
// Last modified: 2026-12-29
//
// Copyright 2026 TGTGamer - All Rights Reserved
//
// Licensed under the Fair Core License, Version 1.0, MIT Future License
// (FCL-1.0-MIT); you may not use this file except in compliance with the
// License in the LICENSE file at the root of this repository. Each version
// becomes available under the MIT license on the second anniversary of the
// date it is made available.
//
// You must not move, change, disable, or circumvent any license key
// functionality in this software, or modify it to remove protected
// functionality.
//
// Contributions are made under the TGTGamer Cooperation Commitment in
// CONTRIBUTING.md, and everyone taking part follows CODE_OF_CONDUCT.md.
//
// DELETING THIS NOTICE AUTOMATICALLY VOIDS YOUR LICENSE
// ------------------------------------------------------------------------------

// The tracker inherits LitElement from a lazily loaded Lovelace component.
// Loading it from the frontend entry point directly breaks cold starts.
Promise.race([
  customElements.whenDefined("ha-panel-lovelace"),
  customElements.whenDefined("hui-view"),
]).then(() => {
  if (!customElements.get("person-tracker-card")) {
    return import("./person-tracker-card.js");
  }
});
