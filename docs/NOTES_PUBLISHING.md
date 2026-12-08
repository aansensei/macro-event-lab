# Notes publication dates and artwork

Each article has its own image and publication metadata in `notes/catalog.json`. The date
in a Markdown filename is the economic release date. It must not be used as the article's
publication date. The current publication metadata follows the first repository commit
that introduced each article, converted to America/Chicago. This is evidence from repository
history, not a verified timestamp of the first public push.

Written dates in review frontmatter remain separate. Newest and oldest ordering use the
recorded publication timestamp, with stable title ties. Unknown dates appear last. The
title sort and topic filters can be combined. Previous and next article links follow the
default publication order, independent of the current list filter.

Keep frozen forecast Markdown and its ledger hash unchanged. Add presentation metadata
outside those files. When adding a post, include a new image, alt text, caption, publication
date, timestamp and introduction commit in the catalog. Do not borrow another post's image.
Set `forecastRole` to `model` for a model-run article so it cannot replace the author's
reasoning link when publication sorting puts the newer model article first.

Econ Notes is a primary navigation tab. The catalog's `featured` flag selects the lead
review on Home and the editorial Notes page. The featured article appears once in the
default list; changing sort or target filters restores the ordinary chronological list.
Home also links the two most recent other articles without waiting for data API requests.
Acknowledged result reviews can be linked from their matching release case once the first
estimate has been revealed. See REVIEW_REMINDERS.md for completion metadata.

The seven current JPEG illustrations are each 768 by 341 pixels and below 60 KB. The article
image is eager and high priority, with explicit dimensions to reserve its layout space.
It is excluded from scroll reveal and the article has no entry fade. Cards reuse the exact
same image URL, loading the first two eagerly and the rest lazily. Hover or focus on a card
or neighbouring link warms its image request. Browser caching can therefore reuse the
thumbnail when opening the article. No network strategy guarantees a zero-time first visit.

The public build copies all seven assets under `notes/`. Tests require every actual post to
have its own existing, compact image and a publication date consistent with Chicago time.
