CREATE OR REPLACE PROCEDURE public."Comment_Delete"(
    INOUT "CommentID" integer
)
LANGUAGE plpgsql
AS $$
BEGIN
    DELETE FROM public."Comment" AS comment
    WHERE comment."CommentID" = $1
    RETURNING comment."CommentID" INTO "CommentID";

    IF NOT FOUND THEN
        RAISE NO_DATA_FOUND USING MESSAGE = 'Comment was not found.';
    END IF;
END;
$$;
