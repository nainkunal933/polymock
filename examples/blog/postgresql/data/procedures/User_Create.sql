CREATE OR REPLACE PROCEDURE public."User_Create"(
    INOUT "UserID" integer,
    INOUT "Username" varchar DEFAULT NULL,
    INOUT "Email" varchar DEFAULT NULL,
    INOUT "FirstName" varchar DEFAULT NULL,
    INOUT "LastName" varchar DEFAULT NULL,
    INOUT "Bio" text DEFAULT NULL,
    INOUT "ProfilePicture" varchar DEFAULT NULL
)
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO public."User" AS blog_user ("UserID", "Username", "Email", "FirstName", "LastName", "Bio", "ProfilePicture")
    VALUES ($1, $2, $3, $4, $5, $6, $7)
    RETURNING blog_user.* INTO "UserID", "Username", "Email", "FirstName", "LastName", "Bio", "ProfilePicture";
END;
$$;
