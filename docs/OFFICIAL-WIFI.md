# Experimental official Frame 2 Wi-Fi uploads

This contribution adds an opt-in route for dashboard picture uploads in Wi-Fi mode. Configure
it through Settings → Devices & services → SwitchBot Frame Control → Configure.
Enable official Wi-Fi uploads and enter the SwitchBot OpenAPI token and secret.
These are separate from the SwitchBot app login. Home Assistant stores them in
its private configuration entry. Options reload only this integration entry.

The uploader prepares an upright JPEG, strips metadata and bounds its encoded
size to 450,000 bytes before Base64 encoding. It reduces quality and then image
dimensions when needed. This conservative budget follows an observed HTTP 413
on a larger diagnostic request. It is not a documented vendor maximum.

The dashboard's portrait/landscape crop and saved 180-degree mounting correction
are applied to official uploads. The app-protocol portrait counter-rotation is
bypassed so the official API receives the intended photo orientation. Verify
orientation during the first dashboard test. If the frame displays the photo
upside down, toggle the mounting correction before sending again.

One official upload request is followed by read-only status polling every ten
seconds for up to five minutes. Requesting state is saved before transmission.
After an uncertain response or HA restart, monitoring resumes without repeating
the upload. A rejected request fails explicitly. Five minutes without an image
change produces an unconfirmed result and no automatic refresh or upload retry.

A changed image URL path is labelled cloud-reported image change. Expiring URL
query signatures are excluded. It is not proof of the exact uploaded target or
visual confirmation. Another phone or automation can also change the picture.
Use one sender during validation. Reusing an identical image may leave the path
unchanged and therefore remain unconfirmed.

Three accepted standalone uploads on a development 7.1-inch Frame 2 started
physical refresh after approximately 20, 23 and 25 seconds without selection
retries. On the final test the API image path changed at the observed completion
of the physical refresh, 63 seconds after submission. Dashboard integration and
orientation still require hardware validation.

Library mode and pending replacement transactions must be resolved before using
this route. Stored-picture selection, notification workflows and deletion use
their existing paths.

To return to app-protocol uploads, disable official Wi-Fi in Configure after the current operation has settled.
