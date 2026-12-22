CREATE TABLE IF NOT EXISTS public."Post" (
    "PostID" integer NOT NULL,
    "Title" varchar(255),
    "Content" text,
    "Category" varchar(100),
    "PublicationDate" timestamp(6) without time zone,
    "Tags" varchar(255),
    CONSTRAINT "PK_Post" PRIMARY KEY ("PostID")
);
