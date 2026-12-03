# Add the demo video to the README

[Back to the demo section](../README.md#demo)

This guide uses the existing **v0.1.0 · Initial beta** release. The poster is original project artwork.

1. Sign in with an account that can edit releases for this repository. Open [v0.1.0](https://github.com/Nazar1Kazakov/christmas-overlay/releases/tag/v0.1.0).
2. Click the **pencil icon** at the upper right of the release. You should see the existing release editor. Keep the existing tag and pre-release settings.
3. In the attachments area below the release notes, click **Attach binaries by dropping them here or selecting them**, or drag your MP4 into the box. Wait for the upload to finish, then click **Update release**.
4. Return to the release page and expand **Assets** if needed. Right-click the MP4 filename, then choose **Copy Link Address**. Copy the file link on the release page, typically ending in `/releases/download/v0.1.0/<filename>.mp4`.
5. Open [README.md](https://github.com/Nazar1Kazakov/christmas-overlay/blob/main/README.md) on `main` and click the **pencil icon**. Find `VIDEO_LINK_SLOT` immediately below `## Demo`. Keep the comment and replace the unlinked poster and the italic status paragraph below it with this block.

```markdown
[![Christmas Overlay demo poster](docs/media/demo-poster.webp)](PASTE_VIDEO_URL_HERE)

[Watch the demo](PASTE_VIDEO_URL_HERE) · MP4 from the v0.1.0 release
```

6. Replace **both** occurrences of `PASTE_VIDEO_URL_HERE` with the copied asset URL. Click **Preview** to check that the poster displays and the text link appears, then select **Commit changes** and save the edit to `main` (or use a pull request if your branch rules require one).
7. Open the public repository page in a signed-out or private browser window. Click the poster and the **Watch the demo** link. Both should open or download the same playable MP4. Check that the release still shows the file under **Assets**.

[GitHub’s instructions for editing a release](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository#editing-a-release)
