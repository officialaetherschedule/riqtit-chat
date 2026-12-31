---
name: Release
about: Internal release checklist template

---

# Release {version}

This issue keeps track of the progress of a release.

## Before Release - Preparation
- [ ] Create the issue to track the release progress
- [ ] Decide the highlights of the release from the merged pull requests
- [ ] Ensure the documentation is up to date and all related pull requests are merged
- [ ] Ensure translations for new user-facing strings are in place

## Release Candidate {release-candidate-version}
- [ ] Tag the release candidate from the default branch
- [ ] Check that the build is passing
- [ ] Ensure the release candidate is published so it can be tested
- [ ] Collect and fix regressions found during testing

<!-- Copy the block above for each additional release candidate -->

## Final Release
- [ ] Ensure the release pull request contains the version history
- [ ] Ensure the build is passing
- [ ] When approved, merge the release pull request
- [ ] Ensure the tag build is passing
- [ ] Verify the published image/artifact for the release
- [ ] After all, edit the release/tag and publish it

## After Release
- [ ] Ensure all of the related issues were closed
- [ ] Ensure all of the related issues were correctly assigned to this version's milestone
- [ ] Announce the release to users where appropriate
