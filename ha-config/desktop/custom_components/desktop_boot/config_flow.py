# ------------------------------------------------------------------------------
# File: ha-config/desktop/custom_components/desktop_boot/config_flow.py
# Project: home-assistant-setup
# Last modified: 2026-12-28
#
# Copyright 2026 TGTGamer - All Rights Reserved
#
# Licensed under the Fair Core License, Version 1.0, MIT Future License
# (FCL-1.0-MIT); you may not use this file except in compliance with the
# License in the LICENSE file at the root of this repository. Each version
# becomes available under the MIT license on the second anniversary of the
# date it is made available.
#
# You must not move, change, disable, or circumvent any license key
# functionality in this software, or modify it to remove protected
# functionality.
#
# Contributions are made under the TGTGamer Cooperation Commitment in
# CONTRIBUTING.md, and everyone taking part follows CODE_OF_CONDUCT.md.
#
# DELETING THIS NOTICE AUTOMATICALLY VOIDS YOUR LICENSE
# ------------------------------------------------------------------------------

"""Register YAML-managed PCs without duplicating credentials in config entries."""

from homeassistant.config_entries import ConfigFlow

from . import DOMAIN


class DesktopFlow(ConfigFlow, domain=DOMAIN):
    """Only the configured local hub can create the registry entry."""

    async def async_step_import(self, user_input):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title="Desktop management", data={})

    async def async_step_user(self, user_input=None):
        return self.async_abort(
            reason="already_configured" if self._async_current_entries() else "yaml_only"
        )
