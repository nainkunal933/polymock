# Blog database schema

## Database metadata

- Data model: `relational`
- Engine: SQL Server
- Databases: `["Blog"]`

## Structure

`init.sql` creates `Blog` and any missing tables. No table has column defaults,
generated values, check constraints, or indexes beyond its primary key.

### dbo.Post

Blog posts. Source: `data/tables/01_Post.sql`.

| Field | Type | Null | Key |
| --- | --- | --- | --- |
| PostID | INT | No | Primary key `PK_Post` |
| Title | NVARCHAR(255) | Yes | |
| Content | NVARCHAR(MAX) | Yes | |
| Category | NVARCHAR(100) | Yes | |
| PublicationDate | DATETIME2(7) | Yes | |
| Tags | NVARCHAR(255) | Yes | |

### dbo.User

Blog users. Source: `data/tables/02_User.sql`.

| Field | Type | Null | Key |
| --- | --- | --- | --- |
| UserID | INT | No | Primary key `PK_User` |
| Username | NVARCHAR(50) | Yes | |
| Email | NVARCHAR(255) | Yes | |
| FirstName | NVARCHAR(100) | Yes | |
| LastName | NVARCHAR(100) | Yes | |
| Bio | NVARCHAR(MAX) | Yes | |
| ProfilePicture | NVARCHAR(255) | Yes | |

### dbo.Comment

Comments by users on posts. Source: `data/tables/03_Comment.sql`.

| Field | Type | Null | Key |
| --- | --- | --- | --- |
| CommentID | INT | No | Primary key `PK_Comment` |
| PostID | INT | Yes | Foreign key `FK_Comment_Post` |
| UserID | INT | Yes | Foreign key `FK_Comment_User` |
| Content | NVARCHAR(MAX) | Yes | |
| Timestamp | DATETIME2(7) | Yes | |

### dbo.Interaction

User interactions with posts. Source: `data/tables/04_Interaction.sql`.

| Field | Type | Null | Key |
| --- | --- | --- | --- |
| InteractionID | INT | No | Primary key `PK_Interaction` |
| UserID | INT | Yes | Foreign key `FK_Interaction_User` |
| PostID | INT | Yes | Foreign key `FK_Interaction_Post` |
| Type | NVARCHAR(50) | Yes | |
| Timestamp | DATETIME2(7) | Yes | |

### Relationships

All are declared foreign keys. Each child row has zero or one parent, and each
parent has zero or more children.

| Child | Parent |
| --- | --- |
| dbo.Comment.PostID | dbo.Post.PostID |
| dbo.Comment.UserID | dbo.User.UserID |
| dbo.Interaction.UserID | dbo.User.UserID |
| dbo.Interaction.PostID | dbo.Post.PostID |

## Population

Each procedure inserts one row and maps every parameter to the column of the same
name. The ID parameter is required and has no default. All other parameters are
optional and default to NULL. These are procedure defaults, not column defaults.

Shared behavior:

- Returns the inserted row, with all columns, through `OUTPUT INSERTED`.
- Sets `NOCOUNT ON` and `XACT_ABORT ON`, and opens no explicit transaction.
- Performs no validation of its own. A NULL or duplicate ID, or a non-NULL foreign
  key without a parent row, fails on the table constraints.
- `init.sql` and the Docker image do not install any procedures.

### dbo.Post

`dbo.Post_Create`, source `data/procedures/Post_Create.sql`.

| Parameter | Type | Required |
| --- | --- | --- |
| @PostID | INT | Yes |
| @Title | NVARCHAR(255) | No |
| @Content | NVARCHAR(MAX) | No |
| @Category | NVARCHAR(100) | No |
| @PublicationDate | DATETIME2(7) | No |
| @Tags | NVARCHAR(255) | No |

### dbo.User

`dbo.User_Create`, source `data/procedures/User_Create.sql`.

| Parameter | Type | Required |
| --- | --- | --- |
| @UserID | INT | Yes |
| @Username | NVARCHAR(50) | No |
| @Email | NVARCHAR(255) | No |
| @FirstName | NVARCHAR(100) | No |
| @LastName | NVARCHAR(100) | No |
| @Bio | NVARCHAR(MAX) | No |
| @ProfilePicture | NVARCHAR(255) | No |

### dbo.Comment

`dbo.Comment_Create`, source `data/procedures/Comment_Create.sql`.

| Parameter | Type | Required |
| --- | --- | --- |
| @CommentID | INT | Yes |
| @PostID | INT | No |
| @UserID | INT | No |
| @Content | NVARCHAR(MAX) | No |
| @Timestamp | DATETIME2(7) | No |

### dbo.Interaction

`dbo.Interaction_Create`, source `data/procedures/Interaction_Create.sql`.

| Parameter | Type | Required |
| --- | --- | --- |
| @InteractionID | INT | Yes |
| @UserID | INT | No |
| @PostID | INT | No |
| @Type | NVARCHAR(50) | No |
| @Timestamp | DATETIME2(7) | No |

## Procedure references

| Target | Procedure | Operation | Source |
| --- | --- | --- | --- |
| dbo.Post | dbo.Post_Read | Read | `data/procedures/Post_Read.sql` |
| dbo.Post | dbo.Post_Update | Update | `data/procedures/Post_Update.sql` |
| dbo.Post | dbo.Post_Delete | Delete | `data/procedures/Post_Delete.sql` |
| dbo.User | dbo.User_Read | Read | `data/procedures/User_Read.sql` |
| dbo.User | dbo.User_Update | Update | `data/procedures/User_Update.sql` |
| dbo.User | dbo.User_Delete | Delete | `data/procedures/User_Delete.sql` |
| dbo.Comment | dbo.Comment_Read | Read | `data/procedures/Comment_Read.sql` |
| dbo.Comment | dbo.Comment_Update | Update | `data/procedures/Comment_Update.sql` |
| dbo.Comment | dbo.Comment_Delete | Delete | `data/procedures/Comment_Delete.sql` |
| dbo.Interaction | dbo.Interaction_Read | Read | `data/procedures/Interaction_Read.sql` |
| dbo.Interaction | dbo.Interaction_Update | Update | `data/procedures/Interaction_Update.sql` |
| dbo.Interaction | dbo.Interaction_Delete | Delete | `data/procedures/Interaction_Delete.sql` |

### Unresolved issues

- The allowed values for `dbo.Interaction.Type` are not defined in the source.
