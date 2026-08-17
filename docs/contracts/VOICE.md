# Voice Contract

Voxtype remains the owner of audio capture and local transcription. Malena
receives text only.

The planned bridge uses a one-shot authorization token:

1. `Super+M` arms Malena and starts Voxtype recording.
2. Key release stops recording.
3. Voxtype sends transcription to the post-process bridge.
4. The bridge atomically consumes an unexpired token.
5. Accepted text is delivered to Malena and suppressed from normal typing.
6. Without a valid token, text passes through unchanged.
7. If delivery fails, text passes through unchanged and the user is notified.

This preserves normal F9 and Voxtype toggle dictation. The bridge never stores
audio and must return quickly without waiting for model inference.
