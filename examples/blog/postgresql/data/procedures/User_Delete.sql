-- Existing foreign keys prevent deletion while comments or interactions reference this row.
CREATE OR REPLACE PROCEDURE public."User_Delete"(
    INOUT "UserID" integer
)
LANGUAGE plpgsql
AS $$
BEGIN
    DELETE FROM public."User" AS blog_user
    WHERE blog_user."UserID" = $1
    RETURNING blog_user."UserID" INTO "UserID";

    IF NOT FOUND THEN
        RAISE NO_DATA_FOUND USING MESSAGE = 'User was not found.';
    END IF;
END;
$$;
