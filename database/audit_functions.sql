-- Database Audit Helper Functions
-- These functions help the audit script query database metadata

-- Function to get all tables in public schema
CREATE OR REPLACE FUNCTION get_table_schemas()
RETURNS TABLE (
    table_name TEXT,
    table_schema TEXT,
    table_type TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        t.table_name::TEXT,
        t.table_schema::TEXT,
        t.table_type::TEXT
    FROM information_schema.tables t
    WHERE t.table_schema = 'public'
    AND t.table_type = 'BASE TABLE'
    ORDER BY t.table_name;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get columns for a specific table
CREATE OR REPLACE FUNCTION get_table_columns(table_name_param TEXT)
RETURNS TABLE (
    column_name TEXT,
    data_type TEXT,
    is_nullable TEXT,
    column_default TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        c.column_name::TEXT,
        c.data_type::TEXT,
        c.is_nullable::TEXT,
        c.column_default::TEXT
    FROM information_schema.columns c
    WHERE c.table_schema = 'public'
    AND c.table_name = table_name_param
    ORDER BY c.ordinal_position;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to check RLS status
CREATE OR REPLACE FUNCTION check_rls_status(table_name_param TEXT)
RETURNS TABLE (
    table_name TEXT,
    rls_enabled BOOLEAN
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        pc.relname::TEXT as table_name,
        pc.relrowsecurity as rls_enabled
    FROM pg_class pc
    JOIN pg_namespace pn ON pc.relnamespace = pn.oid
    WHERE pn.nspname = 'public'
    AND pc.relname = table_name_param
    AND pc.relkind = 'r';
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get RLS policies for a table
CREATE OR REPLACE FUNCTION get_table_policies(table_name_param TEXT)
RETURNS TABLE (
    policy_name TEXT,
    policy_cmd TEXT,
    policy_permissive TEXT,
    policy_roles TEXT[],
    policy_qual TEXT,
    policy_with_check TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        pp.polname::TEXT as policy_name,
        pp.polcmd::TEXT as policy_cmd,
        CASE pp.polpermissive WHEN 'p' THEN 'PERMISSIVE' ELSE 'RESTRICTIVE' END::TEXT as policy_permissive,
        ARRAY(
            SELECT pr.rolname 
            FROM pg_roles pr 
            WHERE pr.oid = ANY(pp.polroles)
        ) as policy_roles,
        pg_get_expr(pp.polqual, pp.polrelid)::TEXT as policy_qual,
        pg_get_expr(pp.polwithcheck, pp.polrelid)::TEXT as policy_with_check
    FROM pg_policy pp
    JOIN pg_class pc ON pp.polrelid = pc.oid
    JOIN pg_namespace pn ON pc.relnamespace = pn.oid
    WHERE pn.nspname = 'public'
    AND pc.relname = table_name_param;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get foreign key relationships
CREATE OR REPLACE FUNCTION get_table_relationships(table_name_param TEXT)
RETURNS TABLE (
    constraint_name TEXT,
    column_name TEXT,
    foreign_table_name TEXT,
    foreign_column_name TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        tc.constraint_name::TEXT,
        kcu.column_name::TEXT,
        ccu.table_name::TEXT as foreign_table_name,
        ccu.column_name::TEXT as foreign_column_name
    FROM information_schema.table_constraints tc
    JOIN information_schema.key_column_usage kcu 
        ON tc.constraint_name = kcu.constraint_name
        AND tc.table_schema = kcu.table_schema
    JOIN information_schema.constraint_column_usage ccu 
        ON ccu.constraint_name = tc.constraint_name
        AND ccu.table_schema = tc.table_schema
    WHERE tc.constraint_type = 'FOREIGN KEY'
    AND tc.table_schema = 'public'
    AND tc.table_name = table_name_param;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get table statistics
CREATE OR REPLACE FUNCTION get_table_stats(table_name_param TEXT)
RETURNS TABLE (
    table_name TEXT,
    row_count BIGINT,
    table_size TEXT
) AS $$
DECLARE
    query_text TEXT;
    row_count_val BIGINT;
BEGIN
    -- Get row count
    query_text := format('SELECT COUNT(*) FROM %I', table_name_param);
    EXECUTE query_text INTO row_count_val;
    
    RETURN QUERY
    SELECT 
        table_name_param::TEXT,
        row_count_val::BIGINT,
        pg_size_pretty(pg_total_relation_size(quote_ident(table_name_param)))::TEXT;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Grant execute permissions to authenticated users
GRANT EXECUTE ON FUNCTION get_table_schemas() TO authenticated;
GRANT EXECUTE ON FUNCTION get_table_columns(TEXT) TO authenticated;
GRANT EXECUTE ON FUNCTION check_rls_status(TEXT) TO authenticated;
GRANT EXECUTE ON FUNCTION get_table_policies(TEXT) TO authenticated;
GRANT EXECUTE ON FUNCTION get_table_relationships(TEXT) TO authenticated;
GRANT EXECUTE ON FUNCTION get_table_stats(TEXT) TO authenticated;

-- Grant execute permissions to service role
GRANT EXECUTE ON FUNCTION get_table_schemas() TO service_role;
GRANT EXECUTE ON FUNCTION get_table_columns(TEXT) TO service_role;
GRANT EXECUTE ON FUNCTION check_rls_status(TEXT) TO service_role;
GRANT EXECUTE ON FUNCTION get_table_policies(TEXT) TO service_role;
GRANT EXECUTE ON FUNCTION get_table_relationships(TEXT) TO service_role;
GRANT EXECUTE ON FUNCTION get_table_stats(TEXT) TO service_role;