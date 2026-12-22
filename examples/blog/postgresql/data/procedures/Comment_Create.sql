CREATE OR REPLACE PROCEDURE public."Comment_Create"(
    INOUT "CommentID" integer,
    INOUT "PostID" integer DEFAULT NULL,
    INOUT "UserID" integer DEFAULT NULL,
    INOUT "Content" text DEFAULT NULL,
    INOUT "Timestamp" timestamp without time zone DEFAULT NULL
)
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO public."Comment" AS comment ("CommentID", "PostID", "UserID", "Content", "Timestamp")
    VALUES ($1, $2, $3, $4, $5)
    RETURNING comment.* INTO "CommentID", "PostID", "UserID", "Content", "Timestamp";
END;
$$;
