# Anicare: project focus and ideas

This is the editable product brief. Update the focus and priorities as the
project evolves. Ideas below are not commitments; only work explicitly
prioritized here or requested by the user should be implemented.

## Mission

Help communities find, protect, rescue, and adopt abandoned or vulnerable
animals by connecting citizens, volunteers, and animal-welfare groups through
shared sightings, a map, community confirmations, and direct communication.

## Audience

- People who see or lose an animal.
- Volunteers, shelters, and animal-welfare organizations.
- People who can offer temporary care or adoption.

## Current focus

Keep publication details focused on the image, its description, animal facts,
and comments; make adoption/rescue easy to find while keeping related sightings
compact.

### Current task

Map filter control sizing and mobile action-bar overlap are fixed. The detail
page puts the description below the image, shows animal facts compactly, and
keeps the adoption/rescue report form separate from community confirmations.
Confirmation and related-pin lists are paged in small groups, and linked pins
share adoption status and sighting history. Unapproved and disputed reports
share a review queue while retaining their individual status labels. A
community-approved adoption or rescue is highlighted on the post itself. Post
actions use one compact button row with a single toggleable panel below it.
Related pins appear in one paged list with inline image previews and single-row
link voting; the status badge sits at the header's upper-right. Comments follow
the post directly. Preserve existing mechanics and Portuguese labels.

## Product principles

- Make it quick to share and find useful animal sightings.
- Treat location, identity, and private messages with care.
- Make community confirmations understandable and resistant to confusion.
- Prefer small, testable improvements over broad rewrites.
- Keep the user-facing experience in Portuguese unless asked otherwise.

## Idea backlog (unprioritized)

Ideas retained from the README roadmap; none of these are approved for
implementation until prioritized.

- Add user settings and a dark mode toggle.
- Consider a global chat for different countries.
- Add reporting for comments, posts, messages, and pins.
- Make pin-confirmation and adoption limits configurable through environment
  variables.
- Add pins for lost animals and allow an animal to be both reported lost and
  rescued/adoptable.
- Explore map filters for lost animals, street sightings, pending votes, and
  saved items.
- Explore adoption actions from another owner's animal pin.
- Group nearby pins at low zoom.
- Add an About page, a how-it-works tutorial, and Patreon support.
- Review the adoption/rescue terminology and workflow.

## Open decisions

- Which single backlog item is the next milestone?
- Should lost-animal reports be a distinct flow or a type of sighting?
- How should map clustering interact with individual animal status and filters?
- What verification and moderation rules should apply to reports and pins?

## Definition of done

- Acceptance criteria are met and directly related tests pass.
- Database changes include an upgrade path and a consistent schema.
- UI changes have been manually checked in the affected flow.
- Documentation and this brief are updated when the product direction changes.
