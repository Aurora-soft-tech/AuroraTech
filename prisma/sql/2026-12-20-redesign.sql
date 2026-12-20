-- One-off migration of the production database to the redesign's schema (prisma/schema.prisma).
-- Run once, inside one transaction: if any statement fails, nothing changes.
--
-- What production held before (made by the `localization` branch):
--   blogs          4 posts from 2024, each with its Arabic translation in title_ar/description_ar/content_ar
--   case_studies   2 test rows ("TEST TEST TEST")
--   "CaseStudy"    empty
-- A plain `prisma db push` would have dropped the Arabic columns, so instead:
--   * every Arabic translation becomes its own row (locale 'ar'), linked to the English post by
--     slug = the English post's id. The English post keeps /blog/<id>/, the Arabic one is /ar/blog/<id>/.
--   * the test case studies and the empty "CaseStudy" table are removed; case_studies is made anew.
-- A backup of all three tables was taken first.

BEGIN;

ALTER TABLE "blogs"
    ADD COLUMN "slug" TEXT,
    ADD COLUMN "locale" TEXT NOT NULL DEFAULT 'en',
    ADD COLUMN "ogImage" TEXT,
    ADD COLUMN "category" TEXT,
    ADD COLUMN "cta" TEXT,
    ADD COLUMN "service" TEXT,
    ADD COLUMN "publishedAt" TIMESTAMP(3);

INSERT INTO "blogs" ("id", "slug", "locale", "image", "title", "description", "content", "keywords", "createdAt", "updatedAt")
SELECT "id" || '-ar', "id", 'ar', "image", "title_ar", COALESCE(NULLIF("description_ar", ''), "description"), "content_ar",
       "keywords", "createdAt", "updatedAt"
FROM "blogs"
WHERE "locale" = 'en' AND COALESCE("title_ar", '') <> '' AND COALESCE("content_ar", '') <> '';

ALTER TABLE "blogs" DROP COLUMN "title_ar", DROP COLUMN "description_ar", DROP COLUMN "content_ar";

CREATE UNIQUE INDEX "blogs_slug_locale_key" ON "blogs"("slug", "locale");

DROP TABLE "CaseStudy";
DROP TABLE "case_studies";

CREATE TABLE "case_studies" (
    "id" TEXT NOT NULL,
    "slug" TEXT NOT NULL,
    "locale" TEXT NOT NULL DEFAULT 'en',
    "order" INTEGER NOT NULL DEFAULT 0,
    "name" TEXT NOT NULL,
    "card" TEXT NOT NULL,
    "kicker" TEXT NOT NULL,
    "h1" TEXT NOT NULL,
    "title" TEXT NOT NULL,
    "description" TEXT NOT NULL,
    "lede" TEXT NOT NULL,
    "body" TEXT NOT NULL,
    "url" TEXT,
    "services" TEXT[],
    "facts" JSONB NOT NULL,
    "cover" TEXT NOT NULL,
    "coverMobile" TEXT NOT NULL,
    "images" JSONB NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,
    CONSTRAINT "case_studies_pkey" PRIMARY KEY ("id")
);
CREATE UNIQUE INDEX "case_studies_slug_locale_key" ON "case_studies"("slug", "locale");

COMMIT;
