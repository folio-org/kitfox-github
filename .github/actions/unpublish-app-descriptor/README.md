# Unpublish Application Descriptor

Removes an application descriptor from the FOLIO Artifact Registry (FAR).

## Description

This composite action unpublishes a FOLIO application descriptor from the FAR registry using the descriptor ID (typically in `name-version` format).

## Inputs

| Input              | Description                                                      | Required | Default             |
|--------------------|------------------------------------------------------------------|----------|---------------------|
| `descriptor-id`    | Descriptor ID (name-version format) to unpublish from FAR        | Yes      | -                   |
| `far-url`          | FAR registry URL                                                 | Yes      | -                   |
| `far-write-token`  | Value of the FAR write header; the header is not sent when empty | No       | `''`                |
| `far-write-header` | Name of the FAR write header                                     | No       | `x-far-write-token` |

## Outputs

| Output              | Description                                        |
|---------------------|----------------------------------------------------|
| `unpublish-status`  | Success/failure status (`success` or `failure`)    |
| `http-code`         | HTTP response code from the unpublish request      |

## Usage

### Example 1: Unpublish descriptor with explicit ID

```yaml
- name: Unpublish Application Descriptor
  uses: folio-org/kitfox-github/.github/actions/unpublish-app-descriptor@master
  with:
    descriptor-id: app-acquisitions-1.0.0
    far-url: ${{ vars.FAR_URL }}
    far-write-token: ${{ secrets.FAR_WRITE_TOKEN }}
```

### Example 2: Check the result

```yaml
- name: Unpublish Application Descriptor
  id: unpublish
  uses: folio-org/kitfox-github/.github/actions/unpublish-app-descriptor@master
  with:
    descriptor-id: ${{ steps.descriptor.outputs.id }}
    far-url: ${{ vars.FAR_URL }}
    far-write-token: ${{ secrets.FAR_WRITE_TOKEN }}

- name: Check Unpublish Status
  if: steps.unpublish.outputs.unpublish-status == 'success'
  run: echo "Descriptor unpublished successfully"
```

## Notes

- The descriptor ID must follow the format `{app-name}-{version}` (e.g., `app-acquisitions-1.0.0`); other values are rejected
- FAR accepts writes only with the write header. Its value is passed to curl through a config on stdin, not on the
  command line, and is masked in the log. Keep it in `kitfox-github` secrets only
- Unpublish failures will cause the action to exit with status code 1
- Response body is logged to stderr on failures for debugging
