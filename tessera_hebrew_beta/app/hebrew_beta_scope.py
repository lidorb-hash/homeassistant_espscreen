"""Limit the isolated beta manager's screen discovery to its explicitly imported device."""
import os

def only_target(screens):
    raw = os.environ.get('TESSERA_BETA_TARGET_NODES', os.environ.get('TESSERA_BETA_TARGET_NODE', ''))
    targets = set(raw.split(',')) - {''}
    return [screen for screen in screens if screen.get('node') in targets]

