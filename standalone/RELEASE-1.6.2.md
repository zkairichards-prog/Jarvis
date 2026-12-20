# Startup settings recovery

The reported startup traceback failed in Store.get while decoding an invalid
settings value. Settings now fall back to the caller's default when JSON is
invalid or has the wrong type. Original rows and other user data are retained.
The desktop UI smoke test seeds malformed settings before constructing the UI.
