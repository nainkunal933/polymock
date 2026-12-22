-- Omit "UserID", or pass NULL, to list all rows.
-- Pass a cursor name and FETCH from it in the same transaction.
CREATE OR REPLACE PROCEDURE public."User_Read"(
    IN "UserID" integer DEFAULT NULL,
    INOUT result refcursor DEFAULT NULL
)
LANGUAGE plpgsql
AS $$
BEGIN
    OPEN result FOR
        SELECT blog_user.*
        FROM public."User" AS blog_user
        WHERE $1 IS NULL OR blog_user."UserID" = $1
        ORDER BY blog_user."UserID";
END;
$$;
