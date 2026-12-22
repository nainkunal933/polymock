-- Replaces all non-key fields; pass NULL explicitly to clear a nullable field.
CREATE OR REPLACE PROCEDURE public."Comment_Update"(
    INOUT "CommentID" integer,
    INOUT "PostID" integer,
    INOUT "UserID" integer,
    INOUT "Content" text,
    INOUT "Timestamp" timestamp without time zone
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE public."Comment" AS comment
    SET "PostID" = $2,
        "UserID" = $3,
        "Content" = $4,
        "Timestamp" = $5
    WHERE comment."CommentID" = $1
    RETURNING comment.* INTO "CommentID", "PostID", "UserID", "Content", "Timestamp";

    IF NOT FOUND THEN
        RAISE NO_DATA_FOUND USING MESSAGE = 'Comment was not found.';
    END IF;
END;
$$;
