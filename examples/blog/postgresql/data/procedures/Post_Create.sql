CREATE OR REPLACE PROCEDURE public."Post_Create"(
    INOUT "PostID" integer,
    INOUT "Title" varchar DEFAULT NULL,
    INOUT "Content" text DEFAULT NULL,
    INOUT "Category" varchar DEFAULT NULL,
    INOUT "PublicationDate" timestamp without time zone DEFAULT NULL,
    INOUT "Tags" varchar DEFAULT NULL
)
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO public."Post" AS post ("PostID", "Title", "Content", "Category", "PublicationDate", "Tags")
    VALUES ($1, $2, $3, $4, $5, $6)
    RETURNING post.* INTO "PostID", "Title", "Content", "Category", "PublicationDate", "Tags";
END;
$$;
