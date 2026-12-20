# Tessera Hebrew Beta (hardware testing only)

Source: lidorb-hash/homeassistant_espscreen@2b8462d5d12562fc33be5ee2b1c319790ab0366c

Separate addon slug, local device profiles and camera port. No device credentials are packaged. Do not run alongside the normal manager during a device test. Back up the original addon and profiles, verify USB recovery and stop the original manager first. Use only the confirmed board; never upload the CI placeholder profile. First start requires a local screen export ZIP and explicit board selection. Hardware acceptance is pending.
