"""
Keyword Categorization Tool
Uses GPT-4o-mini to categorize Amazon party keywords into product type,
theme/occasion, demographic, and non-party flag dimensions.
"""

import json
import os
import sys
import time
from pathlib import Path

import pandas as pd
from openai import OpenAI

from config import (
    BATCH_SIZE,
    MODEL,
    OPENAI_API_KEY,
    SYSTEM_PROMPT,
    USER_PROMPT_TEMPLATE,
)


def load_keywords(file_path: str, keyword_column: int = 2) -> pd.DataFrame:
    """Load keywords from Excel or CSV file.

    Args:
        file_path: Path to the input file
        keyword_column: Column index containing keywords (0-indexed, default=2 for column C)

    Returns:
        DataFrame with the original data
    """
    file_path = Path(file_path)

    if file_path.suffix.lower() == '.csv':
        df = pd.read_csv(file_path)
    elif file_path.suffix.lower() in ['.xlsx', '.xls']:
        df = pd.read_excel(file_path)
    else:
        raise ValueError(f"Unsupported file format: {file_path.suffix}")

    return df


def extract_keywords(df: pd.DataFrame, keyword_column: int = 2) -> list[str]:
    """Extract keywords from the specified column.

    Args:
        df: DataFrame with keyword data
        keyword_column: Column index containing keywords (0-indexed)

    Returns:
        List of unique keywords
    """
    col_name = df.columns[keyword_column]
    keywords = df[col_name].dropna().astype(str).unique().tolist()
    return keywords


def categorize_batch(client: OpenAI, keywords: list[str]) -> tuple[list[dict], dict]:
    """Send a batch of keywords to GPT-4o-mini for categorization.

    Args:
        client: OpenAI client
        keywords: List of keywords to categorize

    Returns:
        Tuple of (categorization results, token usage dict)
    """
    keywords_text = "\n".join(f"- {kw}" for kw in keywords)
    user_prompt = USER_PROMPT_TEMPLATE.format(keywords=keywords_text)

    # Build API call parameters
    api_params = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ],
        "response_format": {"type": "json_object"},
    }

    # Add max tokens for faster responses
    api_params["max_completion_tokens"] = 4000

    response = client.chat.completions.create(**api_params)

    content = response.choices[0].message.content

    # Extract token usage
    usage = {
        "prompt_tokens": response.usage.prompt_tokens,
        "completion_tokens": response.usage.completion_tokens,
        "total_tokens": response.usage.total_tokens
    }

    # Parse JSON response
    try:
        result = json.loads(content)
        # Debug: print first 500 chars of response
        print(f"    DEBUG response preview: {content[:300]}...")

        # Handle various response formats
        if isinstance(result, list):
            return result, usage
        elif isinstance(result, dict) and "keywords" in result:
            return result["keywords"], usage
        elif isinstance(result, dict) and "results" in result:
            return result["results"], usage
        elif isinstance(result, dict) and "data" in result:
            return result["data"], usage
        elif isinstance(result, dict):
            # Single result wrapped in object - return as list
            return [result], usage
        else:
            print(f"Unexpected response format: {type(result)}")
            return [], usage
    except json.JSONDecodeError as e:
        print(f"JSON decode error: {e}")
        print(f"Response content: {content[:500]}")
        return [], usage


def categorize_keywords(keywords: list[str], api_key: str = None) -> pd.DataFrame:
    """Categorize all keywords using GPT-4o-mini.

    Args:
        keywords: List of keywords to categorize
        api_key: OpenAI API key (defaults to config.OPENAI_API_KEY)

    Returns:
        DataFrame with categorization results
    """
    if api_key is None:
        api_key = OPENAI_API_KEY

    client = OpenAI(api_key=api_key)

    all_results = []
    total_batches = (len(keywords) + BATCH_SIZE - 1) // BATCH_SIZE

    # Token usage tracking
    total_prompt_tokens = 0
    total_completion_tokens = 0

    print(f"Processing {len(keywords)} keywords in {total_batches} batches...")

    for i in range(0, len(keywords), BATCH_SIZE):
        batch = keywords[i:i + BATCH_SIZE]
        batch_num = i // BATCH_SIZE + 1

        print(f"  Batch {batch_num}/{total_batches} ({len(batch)} keywords)...")

        try:
            results, usage = categorize_batch(client, batch)
            all_results.extend(results)
            total_prompt_tokens += usage["prompt_tokens"]
            total_completion_tokens += usage["completion_tokens"]
        except Exception as e:
            print(f"  Error in batch {batch_num}: {e}")
            # Add placeholder results for failed batch
            for kw in batch:
                all_results.append({
                    "keyword": kw,
                    "product_type": "ERROR",
                    "theme_category": "ERROR",
                    "occasion": "ERROR",
                    "demographic": "ERROR",
                    "non_party_flag": "ERROR",
                    "identifier": "ERROR"
                })

        # Rate limiting - small delay between batches (disabled for speed)
        # if batch_num < total_batches:
        #     time.sleep(0.5)

    # Print token usage and cost
    print_cost_summary(total_prompt_tokens, total_completion_tokens)

    # Create DataFrame from results
    results_df = pd.DataFrame(all_results)

    return results_df


def print_cost_summary(prompt_tokens: int, completion_tokens: int):
    """Print token usage and estimated cost for GPT-4o-mini."""
    # GPT-4o-mini pricing (as of 2024)
    INPUT_COST_PER_MILLION = 0.15  # $0.15 per 1M input tokens
    OUTPUT_COST_PER_MILLION = 0.60  # $0.60 per 1M output tokens

    input_cost = (prompt_tokens / 1_000_000) * INPUT_COST_PER_MILLION
    output_cost = (completion_tokens / 1_000_000) * OUTPUT_COST_PER_MILLION
    total_cost = input_cost + output_cost

    print("\n" + "-" * 40)
    print("TOKEN USAGE & COST")
    print("-" * 40)
    print(f"  Input tokens:  {prompt_tokens:,}")
    print(f"  Output tokens: {completion_tokens:,}")
    print(f"  Total tokens:  {prompt_tokens + completion_tokens:,}")
    print(f"  Input cost:    ${input_cost:.4f}")
    print(f"  Output cost:   ${output_cost:.4f}")
    print(f"  TOTAL COST:    ${total_cost:.4f}")
    print("-" * 40)


# Output directory for all generated files
OUTPUT_DIR = Path(__file__).parent / "output"


def process_file(
    input_path: str,
    output_path: str = None,
    keyword_column: int = 2,
    api_key: str = None
) -> pd.DataFrame:
    """Process an input file and add categorization columns.

    Args:
        input_path: Path to input Excel/CSV file
        output_path: Path for output file (defaults to output folder)
        keyword_column: Column index containing keywords (0-indexed, default=2)
        api_key: OpenAI API key

    Returns:
        DataFrame with original data plus categorization columns
    """
    input_path = Path(input_path)

    if output_path is None:
        OUTPUT_DIR.mkdir(exist_ok=True)
        output_path = OUTPUT_DIR / f"{input_path.stem}_categorized.csv"

    print(f"Loading data from: {input_path}")
    df = load_keywords(input_path, keyword_column)

    print(f"Loaded {len(df)} rows")

    # Extract unique keywords
    keywords = extract_keywords(df, keyword_column)
    print(f"Found {len(keywords)} unique keywords")

    # Categorize keywords
    results_df = categorize_keywords(keywords, api_key)

    # Get keyword column name
    keyword_col_name = df.columns[keyword_column]

    # Merge results back to original dataframe
    df_merged = df.merge(
        results_df,
        left_on=keyword_col_name,
        right_on="keyword",
        how="left"
    )

    # Drop duplicate keyword column if created
    if "keyword" in df_merged.columns and keyword_col_name != "keyword":
        df_merged = df_merged.drop(columns=["keyword"])

    # Save output
    print(f"Saving results to: {output_path}")
    df_merged.to_csv(output_path, index=False)

    # Print summary statistics
    print_summary(df_merged)

    return df_merged


def print_summary(df: pd.DataFrame):
    """Print summary statistics of categorization results."""
    print("\n" + "=" * 60)
    print("CATEGORIZATION SUMMARY")
    print("=" * 60)

    for col in ["product_type", "theme_category", "occasion", "demographic", "non_party_flag"]:
        if col in df.columns:
            print(f"\n{col.upper().replace('_', ' ')}:")
            counts = df[col].value_counts()
            for value, count in counts.head(10).items():
                pct = count / len(df) * 100
                print(f"  {value}: {count} ({pct:.1f}%)")
            if len(counts) > 10:
                print(f"  ... and {len(counts) - 10} more categories")

    # Show sample identifiers
    if "identifier" in df.columns:
        print(f"\nIDENTIFIER (sample of non-empty values):")
        non_empty = df[df["identifier"].notna() & (df["identifier"] != "") & (df["identifier"] != "N/A")]["identifier"]
        for value in non_empty.head(15):
            print(f"  - {value}")


def main():
    """Main entry point for command-line usage."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Categorize Amazon party keywords using GPT-4o-mini"
    )
    parser.add_argument(
        "input_file",
        help="Path to input Excel (.xlsx) or CSV file"
    )
    parser.add_argument(
        "-o", "--output",
        help="Path for output CSV file (default: output/<input>_categorized.csv)"
    )
    parser.add_argument(
        "-c", "--column",
        type=int,
        default=2,
        help="Column index containing keywords (0-indexed, default: 2 for column C)"
    )
    parser.add_argument(
        "--api-key",
        help="OpenAI API key (default: uses OPENAI_API_KEY env var)"
    )

    args = parser.parse_args()

    try:
        process_file(
            args.input_file,
            args.output,
            args.column,
            args.api_key
        )
        print("\nDone!")
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
