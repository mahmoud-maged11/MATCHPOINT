-- Extend the existing source listing type contract for ITIDA funding programs.
BEGIN;

ALTER TABLE bronze.source_listings
    DROP CONSTRAINT source_listings_opportunity_type_check;

ALTER TABLE bronze.source_listings
    ADD CONSTRAINT source_listings_opportunity_type_check
    CHECK (opportunity_type IN (
        'job', 'internship', 'graduate_program', 'training', 'scholarship',
        'grant', 'competition', 'hackathon', 'freelance', 'volunteering', 'event'
    ));

COMMIT;
