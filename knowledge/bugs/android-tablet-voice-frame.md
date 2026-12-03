# Native AI Voice tablet frame

- **Sabab:** `VoiceV8Screen` kept a browser-prototype phone frame on every window at least 480 dp wide: 430 dp width, capped height and zero native insets. Tablets and landscape phones therefore showed a small rounded phone inside the real window.
- **Fix:** Use the actual available native width/height, preserve IME resizing and apply safe horizontal/top/bottom system insets. Keep the existing Orb, background, conversation, controls and callbacks.
- **Risk:** Geometry must not start another session, change permissions/quota, hide controls under the keyboard/system bars or alter microphone/WebSocket behavior. No backend or audio transport change belongs in this patch.
- **Prevention:** `VoiceV8FlowTest` checks native edge anchors and visible controls at phone, portrait-tablet and landscape-tablet sizes in UZ/RU/TJ, with an already-open fixture session and no provider/network call. Existing Voice flow/Back tests protect start, allowance, examples and exit behavior.
