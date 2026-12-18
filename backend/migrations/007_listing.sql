ALTER TABLE item_actions ADD COLUMN listing_text text
    CHECK (listing_text IS NULL OR (kind='SELL' AND length(listing_text) BETWEEN 1 AND 4000));
