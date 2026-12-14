-- Previous leases used only due. Release never-completed jobs from the old writer.
UPDATE source_jobs SET due=0 WHERE checked IS NULL AND outcome IS NULL AND due>0;
