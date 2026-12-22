CREATE TABLE IF NOT EXISTS public."Comment" (
    "CommentID" integer NOT NULL,
    "PostID" integer,
    "UserID" integer,
    "Content" text,
    "Timestamp" timestamp(6) without time zone,
    CONSTRAINT "PK_Comment" PRIMARY KEY ("CommentID"),
    CONSTRAINT "FK_Comment_Post" FOREIGN KEY ("PostID")
        REFERENCES public."Post" ("PostID"),
    CONSTRAINT "FK_Comment_User" FOREIGN KEY ("UserID")
        REFERENCES public."User" ("UserID")
);
