-- Omit "CommentID", or pass NULL, to list all rows.
-- Pass a cursor name and FETCH from it in the same transaction.
CREATE OR REPLACE PROCEDURE public."Comment_Read"(
    IN "CommentID" integer DEFAULT NULL,
    INOUT result refcursor DEFAULT NULL
)
LANGUAGE plpgsql
AS $$
BEGIN
    OPEN result FOR
        SELECT comment.*
        FROM public."Comment" AS comment
        WHERE $1 IS NULL OR comment."CommentID" = $1
        ORDER BY comment."CommentID";
END;
$$;
