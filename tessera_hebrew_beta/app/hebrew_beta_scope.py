"""Limit the isolated beta manager's screen discovery to its explicitly imported device."""
import os

def only_target(screens):
    target = os.environ.get('TESSERA_BETA_TARGET_NODE')
    if not target:
        return []
    return [screen for screen in screens if screen.get('node') == target]
