-- Replaces all non-key fields; pass NULL explicitly to clear a nullable field.
CREATE OR REPLACE PROCEDURE public."Post_Update"(
    INOUT "PostID" integer,
    INOUT "Title" varchar,
    INOUT "Content" text,
    INOUT "Category" varchar,
    INOUT "PublicationDate" timestamp without time zone,
    INOUT "Tags" varchar
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE public."Post" AS post
    SET "Title" = $2,
        "Content" = $3,
        "Category" = $4,
        "PublicationDate" = $5,
        "Tags" = $6
    WHERE post."PostID" = $1
    RETURNING post.* INTO "PostID", "Title", "Content", "Category", "PublicationDate", "Tags";

    IF NOT FOUND THEN
        RAISE NO_DATA_FOUND USING MESSAGE = 'Post was not found.';
    END IF;
END;
$$;
