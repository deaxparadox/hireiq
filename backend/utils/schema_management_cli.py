# backend/utils/schema_management_cli.py
"""
CLI tool for managing industry schema
Run: python -m utils.schema_management_cli
"""

import click
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
import tabulate
from ml_pipeline.ontologies.schema_manager import industry_schema, IndustrySchemaManager


@click.group()
def cli():
    """Industry Schema Management Tool"""
    pass


@cli.command()
def analytics():
    """View schema usage analytics"""
    summary = industry_schema.get_analytics_summary()
    
    click.echo("\n=== SCHEMA ANALYTICS ===\n")
    
    # Overall stats
    click.echo(f"Total Normalizations: {summary['total_normalizations']:,}")
    click.echo(f"Unique Terms: {summary['unique_terms']}")
    click.echo(f"Cache Size: {summary['cache_size']}")
    click.echo(f"Pending Categories: {summary['pending_categories']}")
    click.echo(f"Failed Terms: {summary['failed_terms']}")
    
    # Top normalizations table
    if summary['top_normalizations']:
        click.echo("\n=== TOP NORMALIZATIONS ===")
        table_data = [
            [n['term'], n['normalized'], n['count'], f"{n['confidence']:.2f}"]
            for n in summary['top_normalizations']
        ]
        click.echo(tabulate.tabulate(
            table_data,
            headers=['Original Term', 'Normalized To', 'Count', 'Avg Confidence'],
            tablefmt='grid'
        ))
    
    # Failed normalizations
    analytics_data = industry_schema.schema.get('usage_analytics', {})
    failed = analytics_data.get('failed_normalizations', [])
    if failed:
        click.echo("\n=== FAILED NORMALIZATIONS ===")
        table_data = [
            [f['term'], f['count'], f.get('last_attempt', 'N/A')]
            for f in failed
        ]
        click.echo(tabulate.tabulate(
            table_data,
            headers=['Term', 'Failures', 'Last Attempt'],
            tablefmt='grid'
        ))


@cli.command()
@click.option('--approve', '-a', multiple=True, help='Terms to approve')
@click.option('--reject', '-r', multiple=True, help='Terms to reject')
def pending(approve, reject):
    """Review pending categories"""
    pending_cats = industry_schema.schema.get('pending_categories', {})
    
    if not pending_cats and not approve and not reject:
        click.echo("No pending categories to review.")
        return
    
    # Process approvals/rejections
    if approve or reject:
        updated = False
        
        for term in approve:
            if term.lower() in pending_cats:
                cat = pending_cats[term.lower()]
                click.echo(f"\nApproving '{term}'...")
                
                # Get parent category
                parent = click.prompt(
                    "Parent category",
                    default=cat.get('fallback_used', 'information_technology')
                )
                
                # Get canonical name
                canonical = click.prompt(
                    "Canonical name",
                    default=cat.get('suggested_name', term)
                )
                
                # Add to schema
                _add_to_schema(canonical, parent, [term])
                
                # Remove from pending
                del pending_cats[term.lower()]
                updated = True
                
                click.echo(f"✓ Added '{canonical}' under '{parent}'")
        
        for term in reject:
            if term.lower() in pending_cats:
                del pending_cats[term.lower()]
                updated = True
                click.echo(f"✗ Rejected '{term}'")
        
        if updated:
            industry_schema.save_schema()
            click.echo("\nSchema updated successfully!")
    
    else:
        # Display pending categories
        click.echo("\n=== PENDING CATEGORIES ===")
        
        table_data = []
        for term, data in sorted(
            pending_cats.items(),
            key=lambda x: x[1]['frequency'],
            reverse=True
        ):
            confidence_avg = (
                sum(data.get('confidence_scores', [])) / 
                len(data.get('confidence_scores', [1]))
            )
            
            table_data.append([
                data.get('suggested_name', term),
                data['frequency'],
                f"{confidence_avg:.2f}",
                data.get('fallback_used', 'N/A'),
                data.get('first_seen', 'N/A')[:10]
            ])
        
        if table_data:
            click.echo(tabulate.tabulate(
                table_data,
                headers=['Term', 'Frequency', 'Avg Conf', 'Fallback', 'First Seen'],
                tablefmt='grid'
            ))
            
            click.echo("\nTo approve: schema-cli pending -a <term>")
            click.echo("To reject: schema-cli pending -r <term>")
        else:
            click.echo("No pending categories.")


@cli.command()
@click.argument('term')
def lookup(term):
    """Look up how a term normalizes"""
    result = industry_schema.normalize(term)
    
    click.echo(f"\n=== NORMALIZATION RESULT ===")
    click.echo(f"Input: '{term}'")
    click.echo(f"Normalized: '{result.normalized}'")
    click.echo(f"Confidence: {result.confidence:.2f}")
    click.echo(f"Method: {result.method}")
    
    if result.gics_code:
        click.echo(f"GICS Code: {result.gics_code}")
    
    if result.parent_category:
        click.echo(f"Parent: {result.parent_category}")
    
    if result.synonyms:
        click.echo(f"\nSynonyms:")
        for syn in result.synonyms:
            click.echo(f"  - {syn}")
    
    if result.metadata:
        click.echo(f"\nMetadata:")
        for key, value in result.metadata.items():
            click.echo(f"  {key}: {value}")


@cli.command()
@click.argument('canonical_name')
@click.argument('parent_category')
@click.option('--synonyms', '-s', multiple=True, help='Synonyms for the category')
@click.option('--gics', help='GICS code')
def add(canonical_name, parent_category, synonyms, gics):
    """Add a new industry category"""
    if _add_to_schema(canonical_name, parent_category, list(synonyms), gics):
        industry_schema.save_schema()
        click.echo(f"✓ Added '{canonical_name}' to schema")
    else:
        click.echo(f"✗ Failed to add category")


@cli.command()
def validate():
    """Validate schema integrity"""
    click.echo("\n=== VALIDATING SCHEMA ===")
    
    issues = []
    schema = industry_schema.schema
    
    # Check for duplicate canonical names
    canonical_names = set()
    
    def check_category(cat_data: Dict, path: str = ""):
        canonical = cat_data.get('canonical_name')
        if canonical:
            if canonical in canonical_names:
                issues.append(f"Duplicate canonical name: '{canonical}' at {path}")
            canonical_names.add(canonical)
        
        # Check subcategories
        for sub_key, sub_data in cat_data.get('subcategories', {}).items():
            check_category(sub_data, f"{path}/{sub_key}")
    
    # Check all industries
    for ind_key, ind_data in schema.get('industries', {}).items():
        check_category(ind_data, f"industries/{ind_key}")
    
    # Check cross-sector themes
    for theme_key, theme_data in schema.get('cross_sector_themes', {}).items():
        check_category(theme_data, f"cross_sector_themes/{theme_key}")
    
    # Check for orphaned GICS codes
    gics_codes = set()
    for canonical, gics in industry_schema._gics_mapping_cache.items():
        gics_codes.add(gics)
    
    # Report
    if issues:
        click.echo(f"Found {len(issues)} issues:")
        for issue in issues:
            click.echo(f"  ⚠️  {issue}")
    else:
        click.echo("✓ Schema validation passed!")
    
    click.echo(f"\nSchema Statistics:")
    click.echo(f"  - Industries: {len(schema.get('industries', {}))}")
    click.echo(f"  - Cross-sector themes: {len(schema.get('cross_sector_themes', {}))}")
    click.echo(f"  - Total canonical names: {len(canonical_names)}")
    click.echo(f"  - GICS mappings: {len(gics_codes)}")
    click.echo(f"  - Pending categories: {len(schema.get('pending_categories', {}))}")


@cli.command()
@click.option('--output', '-o', type=click.Path(), help='Output file path')
def export(output):
    """Export schema for external use"""
    schema_export = {
        'version': industry_schema.version,
        'exported_at': datetime.now().isoformat(),
        'industries': []
    }
    
    # Get all industries with metadata
    for canonical in industry_schema.get_all_industries():
        norm_result = industry_schema.normalize(canonical)
        schema_export['industries'].append({
            'canonical': canonical,
            'gics_code': norm_result.gics_code,
            'synonyms': norm_result.synonyms,
            'parent': norm_result.parent_category
        })
    
    if output:
        with open(output, 'w') as f:
            json.dump(schema_export, f, indent=2)
        click.echo(f"Exported schema to {output}")
    else:
        click.echo(json.dumps(schema_export, indent=2))


def _add_to_schema(canonical_name: str, parent_category: str, 
                   synonyms: List[str], gics_code: Optional[str] = None) -> bool:
    """Helper to add category to schema"""
    schema = industry_schema.schema
    
    # Find parent
    parent_data = None
    parent_path = []
    
    def find_parent(cat_data: Dict, path: List[str]):
        nonlocal parent_data, parent_path
        
        if cat_data.get('canonical_name') == parent_category:
            parent_data = cat_data
            parent_path = path
            return True
        
        for sub_key, sub_data in cat_data.get('subcategories', {}).items():
            if find_parent(sub_data, path + [sub_key]):
                return True
        
        return False
    
    # Search in industries
    for ind_key, ind_data in schema.get('industries', {}).items():
        if find_parent(ind_data, ['industries', ind_key]):
            break
    
    # Search in cross-sector themes
    if not parent_data:
        for theme_key, theme_data in schema.get('cross_sector_themes', {}).items():
            if find_parent(theme_data, ['cross_sector_themes', theme_key]):
                break
    
    if not parent_data:
        click.echo(f"Parent category '{parent_category}' not found")
        return False
    
    # Add to parent's subcategories
    if 'subcategories' not in parent_data:
        parent_data['subcategories'] = {}
    
    # Generate key from canonical name
    key = canonical_name.lower().replace(' ', '_').replace('&', 'and')
    
    parent_data['subcategories'][key] = {
        'canonical_name': canonical_name,
        'parent': parent_category,
        'synonyms': synonyms,
        'added_date': datetime.now().isoformat(),
        'added_by': 'cli',
        'confidence': 0.9
    }
    
    if gics_code:
        parent_data['subcategories'][key]['gics_code'] = gics_code
    
    # Rebuild indices
    industry_schema._build_indices()
    
    return True


if __name__ == '__main__':
    cli()