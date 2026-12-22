-- Existing foreign keys prevent deletion while comments or interactions reference this row.
CREATE OR REPLACE PROCEDURE public."Post_Delete"(
    INOUT "PostID" integer
)
LANGUAGE plpgsql
AS $$
BEGIN
    DELETE FROM public."Post" AS post
    WHERE post."PostID" = $1
    RETURNING post."PostID" INTO "PostID";

    IF NOT FOUND THEN
        RAISE NO_DATA_FOUND USING MESSAGE = 'Post was not found.';
    END IF;
END;
$$;
