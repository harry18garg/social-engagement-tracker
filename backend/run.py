"""Local dev entrypoint: `python run.py` starts the API + UI on port 8000."""

# Patch the ssl module to use the OS certificate store BEFORE anything else
# imports httpx/ssl. Required for corporate networks with TLS inspection.
try:
    import truststore

    truststore.inject_into_ssl()
except Exception:
    pass

import uvicorn

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
