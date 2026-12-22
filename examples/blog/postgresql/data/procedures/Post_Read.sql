-- Omit "PostID", or pass NULL, to list all rows.
-- Pass a cursor name and FETCH from it in the same transaction.
CREATE OR REPLACE PROCEDURE public."Post_Read"(
    IN "PostID" integer DEFAULT NULL,
    INOUT result refcursor DEFAULT NULL
)
LANGUAGE plpgsql
AS $$
BEGIN
    OPEN result FOR
        SELECT post.*
        FROM public."Post" AS post
        WHERE $1 IS NULL OR post."PostID" = $1
        ORDER BY post."PostID";
END;
$$;
