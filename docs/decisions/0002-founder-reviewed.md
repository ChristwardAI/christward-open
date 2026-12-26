# 0002: Enforcing `founder-reviewed`

Status: accepted

The founder chose option B on 2026-12-23. The same day, he decided that items can be marked in the pull request that adds them, instead of a separate one.

## What needed deciding

How to make sure a benchmark item says `founder-reviewed` only when the founder reviewed that exact version. The validator rejects the value unless the item matches the review record.

There are two risks: an item is marked by mistake or without his review, or it is edited after he reviewed it.

GitHub names cannot settle this alone. Claude opens pull requests through the founder's GitHub account, so those pull requests look the same as his own.

## Recommendation

Option B now. Revisit C or D before the first public release.

1. The founder says which items he has reviewed.
2. Claude makes a commit that changes only those statuses and adds a fingerprint of each item to a review record. It can go in the pull request that adds the items. The script checks that each item matches the commit the founder was shown.
3. The founder merges it. That merge is his sign-off.
4. If a reviewed item changes later, its fingerprint no longer matches and the tests fail until it goes back to a lower status and is removed from the record.

This works from a phone and costs nothing. It catches mistakes and later edits. It does not stop someone who deliberately updates the item and the record together, so it still relies on only the founder merging.

Failing tests do not block a merge at the moment, because `main` has no branch rule. The founder has to check that the tests passed before merging.

## Options

| Option | For | Against |
|---|---|---|
| A. Written rule only | Nothing to build | Catches neither risk |
| **B. Review record with fingerprints** | Free, works from a phone, catches later edits | Relies on the founder checking the changes and test results before he merges |
| C. GitHub requires the founder's approval | GitHub blocks the merge | Needs a public repository or a paid plan, and a separate account for Claude |
| D. The founder signs each review with a key only he holds | The strongest proof | Needs his computer and a key to look after, and takes more work for each review |

For option C, GitHub offers [protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) on public repositories for free, and on private ones only with a paid plan. The Team plan was [listed at $4 per user per month](https://github.com/pricing) in December 2026. Also, [authors cannot approve their own pull requests](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/approving-a-pull-request-with-required-reviews), so the founder could not approve ones opened through his account. Administrators [bypass these rules by default](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches), so "Do not allow bypassing the above settings" would have to be on.

## Result

The review record and its check are described in the [benchmark README](../../benchmark/README.md#recording-the-founders-review). The CI configuration did not change.
