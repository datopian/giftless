### Bug fixes

- Downloads through the `basic_streaming` transfer adapter now pass file-like objects to the WSGI server's `wsgi.file_wrapper` (e.g. `sendfile()` in uWSGI) and set `Content-Length`. Previously the file was iterated line by line, so binary objects were sent in ~256-byte chunks, keeping the CPU busy during clones.
