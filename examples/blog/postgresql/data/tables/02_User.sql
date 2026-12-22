CREATE TABLE IF NOT EXISTS public."User" (
    "UserID" integer NOT NULL,
    "Username" varchar(50),
    "Email" varchar(255),
    "FirstName" varchar(100),
    "LastName" varchar(100),
    "Bio" text,
    "ProfilePicture" varchar(255),
    CONSTRAINT "PK_User" PRIMARY KEY ("UserID")
);
