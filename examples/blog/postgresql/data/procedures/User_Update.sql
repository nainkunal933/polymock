-- Replaces all non-key fields; pass NULL explicitly to clear a nullable field.
CREATE OR REPLACE PROCEDURE public."User_Update"(
    INOUT "UserID" integer,
    INOUT "Username" varchar,
    INOUT "Email" varchar,
    INOUT "FirstName" varchar,
    INOUT "LastName" varchar,
    INOUT "Bio" text,
    INOUT "ProfilePicture" varchar
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE public."User" AS blog_user
    SET "Username" = $2,
        "Email" = $3,
        "FirstName" = $4,
        "LastName" = $5,
        "Bio" = $6,
        "ProfilePicture" = $7
    WHERE blog_user."UserID" = $1
    RETURNING blog_user.* INTO "UserID", "Username", "Email", "FirstName", "LastName", "Bio", "ProfilePicture";

    IF NOT FOUND THEN
        RAISE NO_DATA_FOUND USING MESSAGE = 'User was not found.';
    END IF;
END;
$$;
